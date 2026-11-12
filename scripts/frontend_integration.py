"""Existing frontend runners' isolated Django/PostgreSQL fixture server."""

import argparse
import os
from pathlib import Path
import signal
import sys
import uuid
from datetime import timedelta
from tempfile import TemporaryDirectory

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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kind", choices=["auth", "discovery"], required=True)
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
        with TemporaryDirectory(prefix="nocta-integration-media-") as media:
            settings.MEDIA_ROOT = Path(media)
            if args.kind == "discovery":
                seed_catalog(Path(os.environ["NOCTA_TEST_ART_DIR"]))
            execute_from_command_line(
                ["manage.py", "runserver", f"127.0.0.1:{args.port}", "--noreload"]
            )
    finally:
        if state is not None:
            teardown_databases(state, verbosity=0)
        elif connection.settings_dict["NAME"] == test_name:
            # A migration/startup failure must not leave this unique test database behind.
            connection.creation.destroy_test_db(original_name, verbosity=0)


if __name__ == "__main__":
    main()
