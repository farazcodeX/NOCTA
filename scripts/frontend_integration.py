"""Existing frontend runners' isolated Django/PostgreSQL fixture server."""

import argparse
import os
from pathlib import Path
import signal
import sys
import uuid
from contextlib import contextmanager
from datetime import timedelta
from tempfile import TemporaryDirectory
from threading import Event, Thread

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nocta.config import load_local_env


def seed_catalog(art_directory):
    from django.contrib.auth import get_user_model
    from django.core.files.base import ContentFile
    from django.utils import timezone
    from apps.catalog.models import Track, Playlist
    from apps.audio.models import AudioAsset

    users = get_user_model()
    owner = users.objects.create_user(
        username="m3_composer",
        first_name="Mira",
        last_name="Vale",
        email="composer@example.test",
        password="Night-music-4829!long",
        verified=True,
        biography="Aurora ambient composer",
    )
    owner.avatar.save("mira.png", ContentFile((art_directory / "rose-orbit.png").read_bytes()))
    guest = users.objects.create_user(
        username="m3_guest_" + "x" * 100, email="guest@example.test", verified=True
    )
    users.objects.create_user(
        username="m3_listener", email="listener@example.test", password="Night-music-4829!long"
    )
    for index in range(15):
        track = Track.objects.create(
            owner=owner,
            title="M3 Aurora " + ("long title " * 15 if index == 13 else str(index).zfill(2)),
            description="Night textures",
            genre="ambient" if index < 14 else "jazz",
            tags=["night"],
            visibility="public",
            status="published",
            published_at=timezone.now(),
        )
        if index != 0:
            track.artists.add(owner)
        if index == 14:
            track.artists.add(guest)
        if index not in {0, 1}:
            source = "violet-disc" if index % 2 else "blue-blocks"
            track.artwork.save(
                f"track-{index}.png", ContentFile((art_directory / f"{source}.png").read_bytes())
            )
        if index == 1:
            track.artwork = "missing-test.png"
            track.save(update_fields=["artwork"])
        # Test metadata only; this milestone never processes or streams audio.
        AudioAsset.objects.create(
            track=track,
            original_key="test-only",
            playback_key="test-only",
            original_bytes=1,
            reserved_bytes=1,
            duration=100,
            codec="mp3",
            sample_rate=44100,
            state="ready",
        )
    Track.objects.create(owner=owner, title="M3 Private Secret", visibility="private")
    playlist = Playlist.objects.create(
        owner=owner, title="M3 Aurora Collection", description="Night music", visibility="public"
    )
    playlist.artwork.save(
        "playlist.png", ContentFile((art_directory / "blue-blocks.png").read_bytes())
    )


def seed_track_details(art_directory):
    """Deterministic M4 records, exclusively in the disposable integration database."""
    from django.contrib.auth import get_user_model
    from django.core.files.base import ContentFile
    from django.utils import timezone
    from apps.catalog.models import Track
    from apps.audio.models import AudioAsset
    from apps.social.models import Comment

    users = get_user_model()
    owner = users.objects.get(username="m3_composer")
    listener = users.objects.get(username="m3_listener")
    for suffix, title, visibility, deleted in [
        (1, "Midnight Run", "public", False),
        (2, "Private studio notes", "private", False),
        (3, "Deleted studio notes", "public", True),
        (4, "Bare horizons", "public", False),
        (5, "Broken cover study", "public", False),
    ]:
        track = Track.objects.create(
            id=f"44444444-4444-4444-8444-{suffix:012d}",
            owner=owner,
            title=title,
            description="A slow journey through the city after dark.\nAnalog textures, open space, and a little room to breathe."
            if suffix == 1
            else "",
            visibility=visibility,
            status="published",
            deleted=deleted,
            genre="electronic" if suffix != 4 else "",
            tags=["night", "synthwave"] if suffix == 1 else [],
            published_at=timezone.now(),
        )
        if suffix != 4:
            track.artists.add(owner)
        if suffix in {1, 2}:
            track.artwork.save(
                f"m4-{suffix}.png", ContentFile((art_directory / "blue-blocks.png").read_bytes())
            )
        if suffix == 5:
            track.artwork = "missing-m4-artwork.png"
            track.save(update_fields=["artwork"])
        AudioAsset.objects.create(
            track=track,
            original_key="test-only",
            playback_key="test-only",
            original_bytes=1,
            reserved_bytes=1,
            duration=245,
            codec="mp3",
            sample_rate=44100,
            state="ready",
        )
        if suffix == 1:
            for number in range(26):
                offset = 32000 + number * 1000 if number % 2 == 0 else None
                comment = Comment.objects.create(
                    track=track,
                    user=listener if number % 2 else owner,
                    body=f"Night note {number:02d}. The space between these textures feels beautifully unhurried.",
                    offset_ms=offset,
                    timestamp=offset / 1000 if offset is not None else None,
                )
                Comment.objects.filter(pk=comment.pk).update(
                    created_at=timezone.now() - timedelta(minutes=26 - number)
                )


def seed_playback(media):
    """Synthetic MP3 delivery fixture; never production data or a decoder bypass."""
    import subprocess
    from apps.audio.models import AudioAsset

    target = media / "synthetic.mp3"
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-f",
            "lavfi",
            "-i",
            "sine=duration=120",
            "-threads",
            "1",
            "-b:a",
            "128k",
            str(target),
        ],
        check=True,
        capture_output=True,
        timeout=30,
    )
    AudioAsset.objects.update(
        playback_key="synthetic.mp3",
        duration=120,
        waveform=[0.2, 0.4, 0.7, 1, 0.6, 0.4] * 20,
    )


def seed_social():
    """M7 identities and real social events, only in the disposable test database."""
    from django.contrib.auth import get_user_model
    from django.utils import timezone
    from apps.catalog.models import Track
    from apps.audio.models import AudioAsset
    from apps.social.models import Follow
    from apps.social.services import publication, track_action

    users = get_user_model()
    owner = users.objects.get(username="m3_composer")
    listener = users.objects.get(username="m3_listener")
    users.objects.create_user(username="m7_empty", email="empty@example.test")
    hidden = users.objects.create_user(
        username="m7_hidden", email="hidden@example.test", private=True
    )
    Follow.objects.create(follower=hidden, followee=owner)
    for index in range(15):
        fan = users.objects.create_user(
            username=f"m7_fan_{index:02}", email=f"fan{index}@example.test"
        )
        Follow.objects.create(follower=fan, followee=owner)
        Follow.objects.create(follower=owner, followee=fan)
    guest = users.objects.get(username="m7_fan_00")
    track = Track.objects.create(
        owner=guest,
        title="Guest session",
        visibility="public",
        status="published",
        published_at=timezone.now(),
    )
    track.artists.add(owner)
    AudioAsset.objects.create(
        track=track,
        original_key="test-only",
        playback_key="test-only",
        original_bytes=1,
        reserved_bytes=1,
        duration=120,
        codec="mp3",
        sample_rate=44100,
        state="ready",
    )
    public = Track.objects.get(pk="44444444-4444-4444-8444-000000000001")
    publication(owner, public)
    track_action(owner, public.pk, "like")
    # Listener remains unrelated initially; follow through the real UI in the journey.
    assert not Follow.objects.filter(follower=listener, followee=owner).exists()


def seed_notifications():
    from django.contrib.auth import get_user_model
    from apps.catalog.models import Track
    from apps.audio.models import AudioAsset

    owner = get_user_model().objects.get(username="m3_composer")
    draft = Track.objects.create(
        id="88888888-8888-4888-8888-000000000001",
        owner=owner,
        title="A new horizon",
        status="draft",
        visibility="public",
    )
    AudioAsset.objects.create(
        track=draft,
        original_key="test-only",
        original_bytes=1,
        reserved_bytes=1,
        state="ready",
        duration=120,
        codec="mp3",
        sample_rate=44100,
    )


def seed_safety():
    """Cases are created only in the disposable browser integration database."""
    from django.contrib.auth import get_user_model
    from django.utils import timezone

    from apps.catalog.models import Track
    from apps.moderation.models import AccountEnforcement, Case, ContentRestriction, Report
    from apps.moderation.services import submit_report
    from apps.social.models import Comment

    users = get_user_model()
    creator = users.objects.get(username="m3_composer")
    listener = users.objects.get(username="m3_listener")
    track = Track.objects.get(title="Midnight Run")
    private = Track.objects.get(title="M3 Private Secret")
    account_case = Case.objects.create(account=listener, category="other")
    AccountEnforcement.objects.create(
        case=account_case, account=listener, actor=creator, kind="upload", reason="Internal fixture"
    )
    expired_case = Case.objects.create(track=private, category="other")
    expired = ContentRestriction.objects.create(
        case=expired_case, track=private, actor=listener, kind="hide", reason="Internal fixture"
    )
    ContentRestriction.objects.filter(pk=expired.pk).update(
        created_at=timezone.now() - timedelta(days=366)
    )
    report = submit_report(
        listener, {"track": track, "reason": "fraud", "details": "Earlier report"}
    )
    Case.objects.filter(pk=report.case_id).update(state="investigating")
    pagination = users.objects.create_user(
        username="safety_paging", email="paging@example.test", password="Night-music-4829!long"
    )
    for comment in Comment.objects.filter(track=track, user=creator)[:13]:
        submit_report(
            pagination, {"comment": comment, "reason": "other", "details": "Paging record"}
        )
    assert Report.objects.filter(reporter=pagination).count() == 13

    for index in range(7):
        for suspended in (False, True):
            name = f"safety_{'review' if suspended else 'visual'}_{index}"
            member = users.objects.create_user(
                username=name, email=f"{name}@example.test", password="Night-music-4829!long"
            )
            case = Case.objects.create(account=member, category="other")
            AccountEnforcement.objects.create(
                case=case,
                account=member,
                actor=creator,
                kind="suspend" if suspended else "upload",
                reason="Internal fixture",
            )
            owned = Track.objects.create(owner=member, title="Private safety fixture")
            case = Case.objects.create(track=owned, category="other")
            ContentRestriction.objects.create(
                case=case,
                track=owned,
                actor=creator,
                kind="hide",
                reason="Internal fixture",
            )


@contextmanager
def email_worker(enabled):
    if not enabled:
        yield
        return

    from django.db import connections
    from apps.accounts.email_delivery import process_one

    stop = Event()

    def run():
        try:
            while not stop.is_set():
                if not process_one():
                    stop.wait(0.1)
        finally:
            connections.close_all()

    worker = Thread(target=run)
    worker.start()
    try:
        yield
    finally:
        stop.set()
        worker.join()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--kind",
        choices=[
            "auth",
            "discovery",
            "track",
            "playback",
            "library",
            "social",
            "notifications",
            "creator-studio",
            "safety-center",
            "staff-console",
        ],
        required=True,
    )
    parser.add_argument("--port", type=int, required=True)
    args = parser.parse_args()
    load_local_env(Path(__file__).resolve().parents[1] / ".env")
    os.environ["DJANGO_SETTINGS_MODULE"] = "nocta.settings.test"
    from django.conf import settings

    if settings.DATABASES["default"]["HOST"] not in {"localhost", "127.0.0.1", "::1", ""}:
        raise RuntimeError("Frontend integration requires local disposable PostgreSQL.")
    settings.ALLOWED_HOSTS = ["localhost", "127.0.0.1", "testserver"]
    settings.DATABASES["default"].setdefault("TEST", {})["NAME"] = (
        f"test_nocta_{args.kind}_{uuid.uuid4().hex[:10]}"
    )
    settings.EMAIL_BACKEND = "django.core.mail.backends.filebased.EmailBackend"
    settings.EMAIL_FILE_PATH = os.environ["NOCTA_TEST_MAIL_DIR"]
    settings.REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"] = {
        key: "10000/hour" for key in settings.REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"]
    }
    if args.kind == "auth":
        # Exercise actual expiry/rotation without waiting the production access lifetime.
        settings.SIMPLE_JWT = {
            **settings.SIMPLE_JWT,
            "ACCESS_TOKEN_LIFETIME": timedelta(seconds=15),
        }
    if args.kind == "staff-console":
        settings.NOCTA_STAFF_MFA_SECONDS = 45
    import django

    django.setup()
    from django.core.management import execute_from_command_line
    from django.test.utils import setup_databases, teardown_databases

    def stop(*_):
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, stop)
    from django.db import connection

    original_name = connection.settings_dict["NAME"]
    test_name = settings.DATABASES["default"]["TEST"]["NAME"]
    state = None
    try:
        state = setup_databases(verbosity=0, interactive=False)
        with TemporaryDirectory(
            prefix="nocta-integration-media-",
            dir=settings.MEDIA_ROOT if args.kind == "creator-studio" else None,
        ) as media:
            settings.MEDIA_ROOT = Path(media)
            if args.kind in {
                "discovery",
                "track",
                "playback",
                "library",
                "social",
                "notifications",
                "creator-studio",
                "safety-center",
            }:
                seed_catalog(Path(os.environ["NOCTA_TEST_ART_DIR"]))
                if args.kind in {
                    "track",
                    "playback",
                    "library",
                    "social",
                    "notifications",
                    "creator-studio",
                    "safety-center",
                }:
                    seed_track_details(Path(os.environ["NOCTA_TEST_ART_DIR"]))
                if args.kind in {"social", "notifications", "creator-studio"}:
                    seed_social()
                if args.kind == "notifications":
                    seed_notifications()
                if args.kind in {
                    "playback",
                    "library",
                    "social",
                    "notifications",
                    "creator-studio",
                }:
                    # Notification navigation checks compare play sources. Use the
                    # configured lifetime there so a ticket renewal cannot mask a
                    # navigation regression or fail a slow runner.
                    if args.kind in {"playback", "library", "social"}:
                        settings.NOCTA_PLAYBACK_TTL = 6
                    seed_playback(Path(media))
            if args.kind == "safety-center":
                seed_safety()
            if args.kind == "staff-console":
                from frontend_staff_fixtures import seed_staff

                seed_staff(os.environ["NOCTA_TEST_STAFF_FIXTURES"])
            if args.kind == "creator-studio":
                import json
                from django.contrib.auth import get_user_model

                get_user_model().objects.create_user(
                    username="m9_empty",
                    email="m9-empty@example.test",
                    password="Night-music-4829!long",
                    verified=True,
                )
                info = Path(os.environ["NOCTA_TEST_CREATOR_INFO"])
                info.write_text(
                    json.dumps(
                        {
                            "database": connection.settings_dict["NAME"],
                            "media": str(settings.MEDIA_ROOT),
                        }
                    )
                )
            with email_worker(args.kind == "auth"):
                execute_from_command_line(
                    [
                        "manage.py",
                        "runserver",
                        f"{'0.0.0.0' if args.kind == 'creator-studio' else '127.0.0.1'}:{args.port}",
                        "--noreload",
                    ]
                )
    finally:
        if state is not None:
            teardown_databases(state, verbosity=0)
        elif connection.settings_dict["NAME"] == test_name:
            # A migration/startup failure must not leave this unique test database behind.
            connection.creation.destroy_test_db(original_name, verbosity=0)


if __name__ == "__main__":
    main()
