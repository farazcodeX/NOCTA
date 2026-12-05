"""Representative synthetic metadata plan inspection; all inserted rows roll back."""

import argparse
import json
import os
import sys
from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def worker_claim_queries(connection, now, candidate_id, eligible_ids):
    from django.db.models.query import QuerySet
    from apps.audio.services import claim_job

    statements = []
    candidates = None

    def capture_first(queryset):
        nonlocal candidates
        query = queryset if queryset.ordered else queryset.order_by("pk")
        statements.append(query[:1].query.get_compiler(connection.alias).as_sql())
        if len(statements) == 1:
            candidates = query.all()
            candidates.query.select_for_update = False
            return SimpleNamespace(pk=candidate_id)
        return None

    def reject_execution(execute, sql, params, many, context):
        raise RuntimeError("Worker query capture must not execute SQL")

    # Compile the actual worker querysets, stopping before lease or state writes.
    with (
        connection.execute_wrapper(reject_execution),
        patch.object(QuerySet, "first", capture_first),
        patch("apps.audio.services.timezone.now", return_value=now),
    ):
        claim_job.__wrapped__()
    if len(statements) != 2 or candidates is None:
        raise RuntimeError("Expected exactly two worker claim queries")

    (track_sql, track_params), (job_sql, job_params) = statements
    for sql in (track_sql, job_sql):
        if not all(
            fragment in sql
            for fragment in (
                '"available_at" <= %s',
                '"lease_until" < %s',
                '"version_id" IS NOT NULL',
            )
        ):
            raise RuntimeError("Worker claim eligibility shape changed")
    if (
        'INNER JOIN "audio_mediaversion"' not in track_sql
        or 'INNER JOIN "catalog_track"' not in track_sql
        or 'ORDER BY "audio_processingjob"."created_at" ASC LIMIT 1' not in track_sql
        or not track_sql.endswith('FOR NO KEY UPDATE OF "catalog_track" SKIP LOCKED')
        or "JOIN" in job_sql
        or '"audio_processingjob"."id" = %s' not in job_sql
        or 'ORDER BY "audio_processingjob"."id" ASC LIMIT 1' not in job_sql
        or not job_sql.endswith("FOR UPDATE SKIP LOCKED")
        or track_params != (now, "queued", now, "processing")
        or job_params != (*track_params, candidate_id)
    ):
        raise RuntimeError("Worker claim ordering, parameters or lock scope changed")

    # Inspect the same candidate set without row locks, including both lease paths.
    observed_ids = [job.pk for job in candidates]
    if not observed_ids or observed_ids[0] != candidate_id or set(observed_ids) != eligible_ids:
        raise RuntimeError("Unexpected worker candidate eligibility in synthetic fixture")
    return dict(zip(("track_candidate", "fresh_job"), statements, strict=True))


def worker_claim_diagnostics():
    from django.contrib.auth import get_user_model
    from django.db import connection, transaction
    from django.db.models import Count
    from django.utils import timezone
    from apps.audio.models import MediaVersion, ProcessingJob
    from apps.catalog.models import Track

    now = timezone.now()
    past = now - timedelta(minutes=10)
    future = now + timedelta(minutes=10)
    groups = {
        "due_queued": (40, "queued", past, None, True),
        "future_queued": (20, "queued", future, None, True),
        "expired_processing": (20, "processing", past, past, True),
        "unexpired_processing": (20, "processing", past, future, True),
        "versionless_queued": (1, "queued", past, None, False),
        "versionless_processing": (1, "processing", past, past, False),
    }
    tables = ("audio_processingjob", "audio_mediaversion", "catalog_track")

    with transaction.atomic():
        owner = get_user_model().objects.create_user(
            username="worker-plan-fixture", email="worker-plan@example.test"
        )

        def seed(label, count, state, available_at, lease_until, versioned):
            versions = [None] * count
            if versioned:
                tracks = Track.objects.bulk_create(
                    [Track(owner=owner, title=f"{label}-{i}") for i in range(count)],
                    batch_size=500,
                )
                versions = MediaVersion.objects.bulk_create(
                    [
                        MediaVersion(
                            track=track, original_key="fixture", original_bytes=1, reserved_bytes=0
                        )
                        for track in tracks
                    ],
                    batch_size=500,
                )
            return ProcessingJob.objects.bulk_create(
                [
                    ProcessingJob(
                        version=version,
                        state=state,
                        available_at=available_at,
                        lease_until=lease_until,
                    )
                    for version in versions
                ],
                batch_size=500,
            )

        seeded = {label: seed(label, *spec) for label, spec in groups.items()}
        candidate_id = seeded["due_queued"][0].pk
        eligible_ids = {job.pk for job in seeded["due_queued"] + seeded["expired_processing"]}
        controls = [*seeded["versionless_queued"], *seeded["versionless_processing"]]
        ProcessingJob.objects.filter(pk=candidate_id).update(created_at=past)
        ProcessingJob.objects.filter(pk__in=[job.pk for job in controls]).update(
            created_at=past - timedelta(minutes=1)
        )

        datasets = []
        for history in (0, 6000):
            if history:
                seed("completed", history, "done", past, None, True)
            with connection.cursor() as cursor:
                for table in tables:
                    cursor.execute(f"ANALYZE {table}")
                statements = worker_claim_queries(connection, now, candidate_id, eligible_ids)
                plans = {}
                for stage, (sql, parameters) in statements.items():
                    cursor.execute(
                        "EXPLAIN (COSTS TRUE, VERBOSE TRUE, FORMAT TEXT) " + sql, parameters
                    )
                    plans[stage] = {
                        "sql": sql,
                        "parameters": parameters,
                        "estimated_plan": [row[0] for row in cursor.fetchall()],
                    }
            counts = {label: len(rows) for label, rows in seeded.items()}
            counts["completed_history"] = history
            datasets.append(
                {
                    "job_count": ProcessingJob.objects.count(),
                    "fixture_counts": counts,
                    "versionless_by_state": list(
                        ProcessingJob.objects.filter(version__isnull=True)
                        .values("state")
                        .annotate(count=Count("pk"))
                        .order_by("state")
                    ),
                    "eligible_candidate_count": len(eligible_ids),
                    "eligible_versionless_count": 0,  # Verified by the exact candidate ID comparison.
                    "plans": plans,
                }
            )

        with connection.cursor() as cursor:
            cursor.execute("SHOW server_version")
            version = cursor.fetchone()[0]
            cursor.execute(
                "SELECT tablename, indexname, indexdef FROM pg_indexes "
                "WHERE schemaname = current_schema() AND tablename IN (%s, %s, %s) "
                "ORDER BY tablename, indexname",
                tables,
            )
            indexes = cursor.fetchall()
        transaction.set_rollback(True)
    return {"postgresql_version": version, "indexes": indexes, "datasets": datasets}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--worker-claim-only",
        action="store_true",
        help="Explain worker claims without running the broader search and feed diagnostics.",
    )
    args = parser.parse_args()
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "nocta.settings.test")
    if (
        os.environ["DJANGO_SETTINGS_MODULE"] != "nocta.settings.test"
        or os.environ.get("POSTGRES_HOST", "127.0.0.1") not in {"127.0.0.1", "::1", "localhost"}
        or not os.environ.get("POSTGRES_DB", "").startswith(("nocta_plan_", "nocta_perf_"))
    ):
        parser.error(
            "Use test settings and a disposable loopback PostgreSQL database named nocta_plan_* or nocta_perf_*"
        )

    import django

    django.setup()
    from django.contrib.auth import get_user_model
    from django.db import transaction, connection
    from django.utils import timezone
    from apps.catalog.models import Track
    from apps.audio.models import AudioAsset, MediaVersion, ProcessingJob
    from apps.discovery.queries import search, popularity, public_tracks, matched

    if any(
        model.objects.exists() for model in (get_user_model(), Track, MediaVersion, ProcessingJob)
    ):
        parser.error(
            "The migrated disposable PostgreSQL database must have empty account and media tables"
        )
    worker_claim = worker_claim_diagnostics()
    if args.worker_claim_only:
        print(json.dumps({"worker_claim": worker_claim}, indent=2, default=str))
        return

    with transaction.atomic():
        owner = get_user_model().objects.create_user(
            username="plan-" + os.urandom(8).hex(), email=os.urandom(8).hex() + "@example.com"
        )
        rows = Track.objects.bulk_create(
            [
                Track(
                    owner=owner,
                    title=("quartz nebula" if i == 1 else "synthetic song " + str(i)),
                    description="generated query-plan fixture",
                    genre="ambient",
                    status="published",
                    visibility="public",
                    published_at=timezone.now(),
                )
                for i in range(3000)
            ]
        )
        AudioAsset.objects.bulk_create(
            [
                AudioAsset(
                    track=t,
                    original_key="fixture",
                    original_bytes=0,
                    reserved_bytes=0,
                    duration=100,
                    codec="mp3",
                    sample_rate=44100,
                    state="ready",
                )
                for t in rows
            ]
        )
        with connection.cursor() as cursor:
            cursor.execute("ANALYZE catalog_track")
            cursor.execute("ANALYZE audio_audioasset")
            cursor.execute("ANALYZE accounts_user")
        from apps.social.models import Follow, Like, Activity, Notification
        from apps.social.policy import activities, notifications
        from apps.catalog.models import Playlist, PlaylistItem
        from apps.catalog.policy import tracks_for
        from apps.moderation.models import Case, AuditEvent
        from apps.audio.models import UploadSession

        listener = get_user_model().objects.create_user(
            username="plan-listener-" + os.urandom(8).hex(),
            email=os.urandom(8).hex() + "@example.com",
        )
        Follow.objects.create(follower=listener, followee=owner)
        Like.objects.bulk_create([Like(user=listener, track=t) for t in rows[:100]])
        Activity.objects.bulk_create(
            [Activity(actor=owner, track=t, kind="publish_track") for t in rows[:1000]]
        )
        Notification.objects.bulk_create(
            [
                Notification(
                    recipient=owner,
                    actor=listener,
                    track=t,
                    kind="like",
                    event_key="plan-" + str(t.pk),
                )
                for t in rows[:100]
            ]
        )
        playlist = Playlist.objects.create(
            owner=owner, title="Synthetic plan playlist", visibility="public"
        )
        PlaylistItem.objects.bulk_create(
            [
                PlaylistItem(playlist=playlist, track=t, position=i)
                for i, t in enumerate(rows[:1000])
            ]
        )
        cases = Case.objects.bulk_create([Case(track=t, category="spam") for t in rows[:1000]])
        AuditEvent.objects.bulk_create(
            [
                AuditEvent(case=case, actor=owner, event="synthetic.plan", target=str(case.pk))
                for case in cases
            ]
        )
        UploadSession.objects.bulk_create(
            [
                UploadSession(
                    user=owner,
                    track=t,
                    idempotency_key=str(t.pk),
                    expected_bytes=1,
                    reserved_bytes=0,
                    expires_at=timezone.now() + timedelta(hours=1),
                )
                for t in rows[:100]
            ]
        )
        with connection.cursor() as cursor:
            for table in [
                "social_activity",
                "social_notification",
                "catalog_playlistitem",
                "moderation_case",
                "moderation_auditevent",
                "audio_uploadsession",
            ]:
                cursor.execute("ANALYZE " + table)
        plans = {
            name: json.loads(qs.explain(format="json", analyze=True, buffers=True))
            for name, qs in [
                ("search", search("quartz nebula", "track")),
                (
                    "feed",
                    activities()
                    .filter(
                        actor__in=Follow.objects.filter(follower=listener).values("followee_id")
                    )
                    .order_by("-created_at", "-id")[:20],
                ),
                ("notifications", notifications(owner).order_by("-created_at", "id")[:20]),
                (
                    "playlist",
                    PlaylistItem.objects.filter(
                        playlist=playlist, track__in=tracks_for(listener)
                    ).order_by("position")[:20],
                ),
                ("track_detail", tracks_for(listener).filter(pk=rows[1].pk)),
                ("profile", get_user_model().objects.filter(pk=owner.pk)),
                ("moderation_queue", Case.objects.order_by("created_at", "id")[:20]),
                (
                    "audit_history",
                    AuditEvent.objects.filter(case=cases[0]).order_by("created_at", "id")[:20],
                ),
                (
                    "uploads",
                    UploadSession.objects.filter(user=owner, state="initialized").order_by(
                        "-created_at"
                    )[:20],
                ),
                (
                    "text_index_probe",
                    matched(
                        Track.objects.all(),
                        "quartz nebula",
                        ["title", "description", "genre", "tags"],
                        "title",
                    ),
                ),
                ("recent", public_tracks().order_by("-published_at", "id")[:20]),
                ("trending", popularity(public_tracks(), True)[:20]),
            ]
        }
        # Diagnostic only: show whether matching indexes are usable, separately
        # from the planner's natural choice on this small synthetic catalog.
        with connection.cursor() as cursor:
            cursor.execute("SET LOCAL enable_seqscan = off")
        probe = matched(
            Track.objects.all(), "quartz nebula", ["title", "description", "genre", "tags"], "title"
        )
        plans["forced_index_diagnostic"] = json.loads(
            probe.explain(format="json", analyze=True, buffers=True)
        )
        print(
            json.dumps(
                {"synthetic_tracks": 3000, "plans": plans, "worker_claim": worker_claim},
                indent=2,
                default=str,
            )
        )
        transaction.set_rollback(True)


if __name__ == "__main__":
    main()
