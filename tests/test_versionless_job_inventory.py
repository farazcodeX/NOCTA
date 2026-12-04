import json
import re
from datetime import UTC, datetime, timedelta
from io import StringIO
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

import pytest
from django.contrib.auth import get_user_model
from django.core.management import CommandError, call_command
from django.db import connection, transaction
from django.db.migrations.executor import MigrationExecutor
from django.db.models import F
from django.db.models.query import QuerySet

from apps.audio.models import AudioAsset, MediaVersion, ProcessingJob, StorageGarbage, UploadSession
from apps.audio.services import claim_job
from apps.catalog.models import Track

pytestmark = pytest.mark.django_db(transaction=True)
NOW = datetime(2026, 1, 4, 12, tzinfo=UTC)


@pytest.fixture(autouse=True)
def fixed_inventory_clock():
    with patch(
        "apps.audio.management.commands.audit_versionless_jobs.timezone.now", return_value=NOW
    ):
        yield


@pytest.fixture
def sample():
    owner = get_user_model().objects.create_user(
        username="fixture-private-account", email="private-inventory@example.test", used_bytes=90
    )

    def make_track():
        return Track.objects.create(owner=owner, title="private-track-marker")

    def version(track):
        return MediaVersion.objects.create(
            track=track,
            original_key="private-original-marker",
            playback_key="private-playback-marker",
            original_bytes=30,
            reserved_bytes=30,
        )

    def asset(track, active_version=None):
        return AudioAsset.objects.create(
            track=track,
            active_version=active_version,
            original_key="private-asset-marker",
            original_bytes=30,
            reserved_bytes=30,
        )

    def session(track, media_version, state):
        return UploadSession.objects.create(
            user=owner,
            track=track,
            version=media_version,
            idempotency_key=str(track.pk),
            expected_bytes=30,
            reserved_bytes=0,
            expires_at=NOW + timedelta(hours=1),
            staging_key="private-staging-marker",
            state=state,
        )

    ambiguous = make_track()
    active = version(ambiguous)
    version(ambiguous)
    session(ambiguous, active, "ready")
    direct = make_track()
    direct_version = version(direct)
    session(direct, direct_version, "ready")
    staging = make_track()
    session(staging, None, "uploaded")
    track_queued, track_processing = make_track(), make_track()

    def job(state, age, availability, lease=None, **links):
        obj = ProcessingJob.objects.create(
            state=state,
            available_at=NOW + availability,
            lease_until=lease,
            lease_token=uuid4() if lease is not None else None,
            error="private-error-marker",
            **links,
        )
        ProcessingJob.objects.filter(pk=obj.pk).update(created_at=NOW - age)
        return obj

    return {
        "due": job("queued", timedelta(days=8), timedelta(), asset=asset(ambiguous, active)),
        "future": job("queued", timedelta(minutes=30), timedelta(hours=1)),
        "expired": job("processing", timedelta(hours=2), timedelta(), NOW - timedelta(seconds=5)),
        "unexpired": job("processing", timedelta(minutes=5), timedelta(), NOW),
        "missing_lease": job("processing", timedelta(minutes=1), timedelta()),
        "done": job("done", timedelta(days=7), timedelta(), asset=asset(direct, direct_version)),
        "failed": job("failed", timedelta(days=1), timedelta(), asset=asset(staging)),
        "cancelled": job("cancelled", timedelta(days=9), timedelta()),
        "unknown": job("x@y.test", -timedelta(seconds=10), timedelta()),
        "versioned_queued": job("queued", timedelta(), timedelta(), version=version(track_queued)),
        "versioned_processing": job(
            "processing",
            timedelta(),
            timedelta(),
            NOW - timedelta(seconds=1),
            version=version(track_processing),
        ),
        "canonical_active_job": job("done", timedelta(), timedelta(), version=active),
        "garbage": StorageGarbage.objects.create(key="private-garbage-marker"),
    }


def snapshot():
    models = (
        get_user_model(),
        Track,
        ProcessingJob,
        AudioAsset,
        MediaVersion,
        UploadSession,
        StorageGarbage,
    )
    return {model: list(model.objects.order_by("pk").values()) for model in models}


def run_command(output_format="json", limit=50):
    stdout = StringIO()
    call_command("audit_versionless_jobs", format=output_format, limit=limit, stdout=stdout)
    return stdout.getvalue()


def test_inventory_groups_context_and_time_boundaries(sample):
    result = json.loads(run_command())
    assert result["total_jobs"] == 12
    assert result["versionless_jobs"] == result["detail_count"] == 9
    assert result["versionless_percentage"] == 75
    assert not result["details_truncated"]
    assert result["counts"]["job_state"] == {
        "queued": 2,
        "processing": 3,
        "done": 1,
        "failed": 1,
        "cancelled": 1,
        "unknown": 1,
    }
    assert (
        result["counts"]["asset_present"]
        == result["counts"]["track_established"]
        == {"yes": 3, "no": 6}
    )
    assert result["counts"]["session_context"] == {
        "asset_active_version": 2,
        "track_only": 1,
        "unavailable": 6,
    }
    assert result["counts"]["lease_condition"] == {"expired": 1, "unexpired": 1, "missing": 7}
    assert result["counts"]["availability"] == {"due": 8, "future": 1}
    assert result["counts"]["age_bucket"] == {
        "over_7_days": 2,
        "1_to_7_days": 2,
        "2_to_24_hours": 1,
        "30_minutes_to_2_hours": 1,
        "5_to_30_minutes": 1,
        "under_5_minutes": 1,
        "future": 1,
    }
    assert result["operational_summary"] == {
        "versionless_jobs": 9,
        "claim_eligible": 0,
        "direct_job_session_links": 0,
        "otherwise_due_but_excluded": 2,
        "queued": 2,
        "queued_over_alert_age": 2,
        "processing_scratch_guard": 3,
        "expired_leases": 1,
        "missing_processing_leases": 1,
        "missing_processing_lease_tokens": 1,
        "oldest_versionless_queued_age_seconds": 691200,
    }

    records = {row["id"]: row for row in result["records"]}
    assert set(records) == {
        str(sample[name].pk)
        for name in (
            "due",
            "future",
            "expired",
            "unexpired",
            "missing_lease",
            "done",
            "failed",
            "cancelled",
            "unknown",
        )
    }
    due = records[str(sample["due"].pk)]
    assert due["association_ambiguous"] and due["asset_id"] and due["track_id"]
    assert due["active_version_has_job"] and due["track_has_versions"]
    assert due["session_context"] == "asset_active_version"
    assert not due["direct_upload_session_present"]
    assert due["otherwise_due"] and not due["claim_eligible"] and not due["version_present"]
    assert due["risk_classifications"] == ["ACTIVE_QUEUE_RISK", "RELATIONSHIP_AMBIGUITY"]
    assert records[str(sample["expired"].pk)]["lease_remaining_seconds"] == -5
    assert records[str(sample["unexpired"].pk)]["lease_remaining_seconds"] == 0
    assert records[str(sample["unexpired"].pk)]["lease_token_present"]
    assert str(sample["unexpired"].lease_token) not in json.dumps(result)
    assert "STALE_LEASE_REVIEW" in records[str(sample["missing_lease"].pk)]["risk_classifications"]
    assert records[str(sample["unknown"].pk)]["job_state"] == "unknown"
    assert (
        "UNKNOWN_REQUIRES_INVESTIGATION"
        in records[str(sample["unknown"].pk)]["risk_classifications"]
    )
    assert records[str(sample["done"].pk)]["risk_classifications"] == [
        "HISTORICAL_RECORD_REVIEW",
        "NO_IMMEDIATE_OPERATIONAL_RISK",
    ]
    assert records[str(sample["failed"].pk)]["session_context"] == "track_only"


@pytest.mark.parametrize("output_format", ["text", "json"])
def test_inventory_is_bounded_private_and_read_only(sample, output_format):
    before = snapshot()
    statements = []
    transaction_mode = "SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY"

    def check_sql(execute, sql, params, many, context):
        if not statements:
            assert sql == transaction_mode
            result = execute(sql, params, many, context)
            with connection.connection.cursor() as raw:
                assert raw.execute("SHOW transaction_read_only").fetchone() == ("on",)
                assert raw.execute("SHOW transaction_isolation").fetchone() == ("repeatable read",)
        else:
            assert sql.lstrip().upper().startswith("SELECT ")
            assert not re.search(r"\bFOR\s+(?:(?:NO KEY )?UPDATE|(?:KEY )?SHARE)\b", sql, re.I)
            result = execute(sql, params, many, context)
        statements.append(sql)
        return result

    with (
        connection.execute_wrapper(check_sql),
        patch("apps.audio.services.claim_job", side_effect=AssertionError("Worker invoked")),
        patch("apps.audio.services.process_one", side_effect=AssertionError("Worker invoked")),
        patch(
            "apps.audio.storage.LocalPrivateStorage.__init__",
            side_effect=AssertionError("Storage initialized"),
        ),
    ):
        output = run_command(output_format, limit=2)
    assert len(statements) == 4
    assert snapshot() == before
    assert output == run_command(output_format, limit=2)
    assert snapshot() == before
    for marker in (
        "private-inventory@example.test",
        "private-account",
        "private-track-marker",
        "private-original-marker",
        "private-playback-marker",
        "private-asset-marker",
        "private-staging-marker",
        "private-error-marker",
        "private-garbage-marker",
        "x@y.test",
    ):
        assert marker not in output
    assert str(sample["cancelled"].pk) in output and str(sample["due"].pk) in output
    assert str(sample["future"].pk) not in output
    if output_format == "text":
        assert "Versionless jobs: 9 of 12" in output
        assert "Detail rows: 2 of 9 (truncated: yes)" in output
    else:
        data = json.loads(output)
        assert len(data["records"]) == data["detail_count"] == 2
        assert data["details_truncated"]
        assert data["counts"]["job_state"]["processing"] == 3


def test_empty_inventory_and_context_guards():
    result = json.loads(run_command(limit=0))
    assert result["total_jobs"] == result["versionless_percentage"] == 0
    assert result["records"] == [] and not result["details_truncated"]
    with transaction.atomic():
        with pytest.raises(CommandError, match="fresh autocommit"):
            run_command()
    with pytest.raises(CommandError, match="--limit"):
        run_command(limit=-1)


def test_aggregate_only_with_rows(sample):
    statements = []

    def count_sql(execute, sql, params, many, context):
        statements.append(sql)
        return execute(sql, params, many, context)

    with connection.execute_wrapper(count_sql):
        result = json.loads(run_command(limit=0))
    assert len(statements) == 3
    assert sum(sql.startswith("SELECT ") for sql in statements) == 2
    assert result["versionless_jobs"] == 9 and result["details_truncated"]
    assert result["records"] == [] and result["detail_count"] == 0


def test_inventory_time_predicates_match_actual_claim_filters(sample):
    captured = []
    chosen = sample["versioned_queued"]

    def capture_first(queryset):
        read_only = queryset.all()
        read_only.query.select_for_update = False
        captured.append(read_only)
        return SimpleNamespace(pk=chosen.pk) if len(captured) == 1 else None

    with patch.object(QuerySet, "first", capture_first):
        assert claim_job.__wrapped__() is None
    candidate, fresh = captured
    assert set(candidate.values_list("pk", flat=True)) == {
        chosen.pk,
        sample["versioned_processing"].pk,
    }
    assert list(fresh.values_list("pk", flat=True)) == [chosen.pk]
    ProcessingJob.objects.filter(pk=chosen.pk).update(state="cancelled")
    assert not fresh.exists()


@pytest.fixture
def legacy_media_link_schema():
    executor = MigrationExecutor(connection)
    latest = executor.loader.graph.leaf_nodes()
    executor.migrate([("audio", "0004_media_relationship_keys")])
    try:
        yield
    finally:
        AudioAsset.objects.filter(active_version__isnull=False).exclude(
            track_id=F("active_version__track_id")
        ).update(active_version=None)
        MigrationExecutor(connection).migrate(latest)


def test_cross_track_active_version_is_ambiguous_without_session_attribution(
    legacy_media_link_schema,
):
    owner = get_user_model().objects.create_user(username="first", email="first@example.test")
    other = get_user_model().objects.create_user(username="second", email="second@example.test")
    track = Track.objects.create(owner=owner, title="first track")
    other_track = Track.objects.create(owner=other, title="second track")
    version = MediaVersion.objects.create(
        track=other_track,
        original_key="fixture",
        original_bytes=1,
        reserved_bytes=0,
    )
    UploadSession.objects.create(
        user=other,
        track=other_track,
        version=version,
        idempotency_key="fixture",
        expected_bytes=1,
        reserved_bytes=0,
        expires_at=NOW,
        state="ready",
    )
    asset = AudioAsset.objects.create(
        track=track,
        active_version=version,
        original_key="fixture",
        original_bytes=1,
        reserved_bytes=0,
    )
    ProcessingJob.objects.create(asset=asset, state="done", available_at=NOW)
    output = run_command()
    [row] = json.loads(output)["records"]
    assert row["track_id"] == str(track.pk)
    assert row["asset_active_version_present"] and not row["asset_active_version_on_track"]
    assert row["association_ambiguous"] and row["session_context"] == "unavailable"
    assert "RELATIONSHIP_AMBIGUITY" in row["risk_classifications"]
    assert str(other.pk) not in output and str(other_track.pk) not in output
