"""Representative synthetic metadata plan inspection; all inserted rows roll back."""

import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def main():
    from nocta.config import load_local_env

    load_local_env(Path(__file__).resolve().parents[1] / ".env")
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "nocta.settings.development")
    import django

    django.setup()
    from django.contrib.auth import get_user_model
    from django.db import transaction, connection
    from django.utils import timezone
    from apps.catalog.models import Track
    from apps.audio.models import AudioAsset
    from apps.discovery.queries import search, popularity, public_tracks, matched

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
        from apps.audio.models import UploadSession, MediaVersion, ProcessingJob
        from datetime import timedelta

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
        versions = MediaVersion.objects.bulk_create(
            [
                MediaVersion(track=t, original_key="synthetic", original_bytes=1, reserved_bytes=0)
                for t in rows[:100]
            ]
        )
        ProcessingJob.objects.bulk_create([ProcessingJob(version=v) for v in versions])
        with connection.cursor() as cursor:
            for table in [
                "social_activity",
                "social_notification",
                "catalog_playlistitem",
                "moderation_case",
                "moderation_auditevent",
                "audio_uploadsession",
                "audio_processingjob",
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
                    "job_claim",
                    ProcessingJob.objects.select_for_update(skip_locked=True)
                    .filter(state="queued", available_at__lte=timezone.now())
                    .order_by("created_at")[:1],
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
        print(json.dumps({"synthetic_tracks": 3000, "plans": plans}, indent=2))
        transaction.set_rollback(True)


if __name__ == "__main__":
    main()
