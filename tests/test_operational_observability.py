"""Private snapshots and bounded operational events on synthetic data."""

import io
import json
import logging
from datetime import timedelta
from types import SimpleNamespace

import pytest
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.management import CommandError, call_command
from django.utils import timezone

from apps.audio.cleanup import cleanup
from apps.audio.models import MediaVersion, ProcessingJob, StorageGarbage
from apps.catalog.models import Track
from nocta.observability import SafeJSONFormatter


@pytest.mark.django_db
def test_worker_snapshot_bounds_labels_and_distinguishes_queue_conditions(
    tmp_path, settings, monkeypatch
):
    from nocta.operations.metrics import snapshot

    now = timezone.now()
    monkeypatch.setattr(timezone, "now", lambda: now)
    settings.MEDIA_ROOT = tmp_path
    settings.NOCTA_BACKUP_STATUS_FILE = ""
    settings.NOCTA_ALERT_QUEUE_SECONDS = 300
    settings.NOCTA_ALERT_FAILED_JOBS = 2

    owner = get_user_model().objects.create_user(
        username="fixture-private-owner", email="private-owner@example.test"
    )
    track = Track.objects.create(owner=owner, title="private-title")
    first = MediaVersion.objects.create(
        track=track, original_key="private-input", original_bytes=1, reserved_bytes=1
    )
    second = MediaVersion.objects.create(
        track=track, original_key="private-input-two", original_bytes=1, reserved_bytes=1
    )
    retried = ProcessingJob.objects.create(version=first, attempts=1, available_at=now)
    ProcessingJob.objects.create(version=second, available_at=now + timedelta(seconds=1))
    versionless = ProcessingJob.objects.create(available_at=now)
    ProcessingJob.objects.filter(pk=versionless.pk).update(created_at=now - timedelta(seconds=750))
    processing = ProcessingJob.objects.create(
        state="processing", lease_until=now - timedelta(seconds=1), attempts=2
    )
    ProcessingJob.objects.filter(pk=processing.pk).update(updated_at=now - timedelta(seconds=250))
    ProcessingJob.objects.create(state="processing")
    ProcessingJob.objects.create(state="processing", lease_until=now)
    ProcessingJob.objects.create(state="failed", error="decoder_timeout", attempts=3)
    ProcessingJob.objects.create(state="failed", error="sensitive-decoder-error")
    ProcessingJob.objects.create(state="done")
    ProcessingJob.objects.create(state="x@y.test")
    StorageGarbage.objects.create(key="private-garbage")
    cache.set("nocta-media-worker", (now - timedelta(seconds=5)).isoformat(), 120)
    try:
        result = snapshot()
    finally:
        cache.delete("nocta-media-worker")

    assert result["jobs"] == {"queued": 3, "processing": 3, "failed": 2, "done": 1, "unknown": 1}
    assert result["queue_oldest_seconds"] == 750
    assert result["processing_oldest_update_age_seconds"] == 250
    assert result["expired_leases"] == result["processing_without_lease"] == 1
    assert result["active_versionless_jobs"] == 4
    assert result["due_versioned_jobs"] == result["due_versioned_retries"] == 1
    assert result["retried_jobs"] == 2
    assert result["worker_heartbeat_age_seconds"] == 5
    assert result["media_cleanup_pending"] == 1
    assert result["storage_available"]
    assert result["storage_free_bytes"] is not None
    assert result["failed_job_reasons"] == {
        "invalid_media": 0,
        "decoder_terminated": 0,
        "decoder_timeout": 1,
        "processing_failed": 0,
        "superseded": 0,
        "other": 1,
    }
    assert {
        "processing_lease_missing",
        "versionless_jobs_active",
        "lease_expired",
        "queue_old",
        "processing_failures",
    } <= set(result["alerts"])
    assert "worker_stale" not in result["alerts"]
    serialized = json.dumps(result)
    for private in (
        "private-owner@example.test",
        "private-title",
        "private-input",
        "private-garbage",
        "sensitive-decoder-error",
        "x@y.test",
        str(retried.pk),
        str(tmp_path),
    ):
        assert private not in serialized


@pytest.mark.django_db
@pytest.mark.parametrize("disk_failure", [False, True], ids=["missing-root", "disk-probe-error"])
def test_storage_unavailable_keeps_database_snapshot_private(
    tmp_path, settings, monkeypatch, disk_failure
):
    from nocta.operations import metrics

    settings.MEDIA_ROOT = tmp_path if disk_failure else tmp_path / "private-media-directory"
    status = tmp_path / "private-backup-status"
    status.write_text("[]")
    settings.NOCTA_BACKUP_STATUS_FILE = status
    if disk_failure:

        def unavailable(root):
            raise OSError(f"Sensitive disk error at {root}")

        monkeypatch.setattr(metrics.shutil, "disk_usage", unavailable)

    output = io.StringIO()
    with pytest.raises(CommandError, match="Operational alert conditions detected"):
        call_command("operations_status", check=True, stdout=output)
    raw = output.getvalue()
    result = json.loads(raw)
    assert result["database"] and "jobs" in result
    assert not result["storage_available"]
    assert result["storage_free_bytes"] is result["storage_free_percent"] is None
    assert {"storage_unavailable", "backup_unverified"} <= set(result["alerts"])
    assert "storage_low" not in result["alerts"]
    assert not result["backup_ok"]
    assert str(tmp_path) not in raw and "Sensitive disk error" not in raw


@pytest.mark.django_db
def test_storage_cleanup_emits_only_aggregate_failures_and_keeps_retriable_rows(
    tmp_path, caplog, monkeypatch
):
    from apps.audio import cleanup as cleanup_module

    failures = ("private-key-1", "private-key-2")
    successes = ("private-key-3",)
    for key in failures + successes:
        StorageGarbage.objects.create(key=key)

    def delete(key):
        if key in failures:
            raise OSError(f"Private deletion error at {key}")

    monkeypatch.setattr(
        cleanup_module, "storage", lambda create: SimpleNamespace(root=tmp_path, delete=delete)
    )
    with caplog.at_level(logging.WARNING, logger="nocta.media.cleanup"):
        assert cleanup(dry_run=True)["files"] == 3
        assert not caplog.records
        assert cleanup()["files"] == 3
    assert set(StorageGarbage.objects.values_list("key", flat=True)) == set(failures)
    [record] = caplog.records
    output = SafeJSONFormatter().format(record)
    data = json.loads(output)
    assert data["event"] == "media_cleanup_failed" and data["failed_deletions"] == 2
    assert "Private deletion error" not in output
    assert not any(key in output for key in failures + successes)


def test_media_worker_runtime_error_distinguished_from_unrelated_logs():
    record = logging.LogRecord(
        "apps.audio.management.commands.process_audio",
        logging.ERROR,
        "private-module",
        1,
        "media_worker_unavailable",
        ("sensitive-argument",),
        None,
    )
    output = SafeJSONFormatter().format(record)
    assert json.loads(output)["event"] == "media_worker_unavailable"
    assert "sensitive-argument" not in output and "private-module" not in output
    record.msg = "Sensitive unrelated error"
    output = SafeJSONFormatter().format(record)
    assert json.loads(output)["event"] == "application_log"
    assert "Sensitive unrelated error" not in output


@pytest.mark.parametrize("count", [None, "sensitive-unexpected-value", True])
def test_cleanup_log_formatter_omits_unvalidated_count(count):
    record = logging.LogRecord(
        "nocta.media.cleanup", logging.WARNING, "", 1, "media_cleanup_failed", (), None
    )
    if count is not None:
        record.failed_deletions = count
    output = SafeJSONFormatter().format(record)
    data = json.loads(output)
    assert data["event"] == "media_cleanup_failed"
    assert "failed_deletions" not in data
    assert "sensitive-unexpected-value" not in output
