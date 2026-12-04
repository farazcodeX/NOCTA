import io
import subprocess
import wave
from concurrent.futures import ThreadPoolExecutor

import pytest
from django.conf import settings as django_settings
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import close_old_connections, connection
from django.test.utils import CaptureQueriesContext
from PIL import Image
from rest_framework.exceptions import ValidationError
from rest_framework.test import APIClient

from apps.accounts.email_delivery import process_one as process_email
from apps.audio.cleanup import cleanup
from apps.audio.models import AudioAsset, StorageGarbage, UploadSession
from apps.audio.services import activate, claim_job, fail, upload
from apps.audio.storage import storage
from apps.audio.uploads import complete, initiate, receive
from apps.catalog.models import Playlist, PlaylistItem, Track
from tests.test_audio import make_file

pytestmark = pytest.mark.django_db


def user(name="security"):
    return get_user_model().objects.create_user(
        username=name, email=name + "@example.com", verified=True
    )


@pytest.mark.django_db(transaction=True)
def test_avatar_and_artwork_permissions(tmp_path, settings):
    settings.MEDIA_ROOT = tmp_path
    owner = user()
    c = APIClient()
    c.force_authenticate(owner)
    image = io.BytesIO()
    Image.new("RGB", (10, 10), "red").save(image, "PNG")
    r = c.patch(
        "/api/v1/me/",
        {"avatar": SimpleUploadedFile("avatar.png", image.getvalue())},
        format="multipart",
    )
    assert r.status_code == 200, r.data
    avatar = c.get(r.data["avatar_url"])
    assert avatar.status_code == 200
    avatar.close()
    owner.private = True
    owner.save()
    c.force_authenticate(None)
    assert c.get("/api/v1/users/security/avatar/").status_code == 404
    c.force_authenticate(owner)
    r = c.post(
        "/api/v1/tracks/",
        {"title": "Artwork", "artwork": SimpleUploadedFile("art.png", image.getvalue())},
        format="multipart",
    )
    assert r.status_code == 201, r.data
    image_response = c.get(r.data["artwork_url"])
    assert image_response.status_code == 200
    image_response.close()
    c.force_authenticate(None)
    assert c.get(r.data["artwork_url"]).status_code == 404


def test_weak_reset_is_validation_error():
    from django.core import mail

    u = user()
    c = APIClient()
    c.post("/api/v1/auth/password-reset/", {"email": u.email})
    assert process_email()
    token = mail.outbox[-1].body.split()[-1]
    r = c.post("/api/v1/auth/password-reset/confirm/", {"token": token, "password": "123"})
    assert r.status_code == 400
    assert "error" in r.data


def test_playlist_query_count_does_not_grow():
    owner = user()
    c = APIClient()
    c.force_authenticate(owner)
    t = Track.objects.create(owner=owner, title="Private")
    for i in range(10):
        p = Playlist.objects.create(owner=owner, title=str(i))
        PlaylistItem.objects.create(playlist=p, track=t, position=0)
    with CaptureQueriesContext(connection) as queries:
        r = c.get("/api/v1/playlists/")
    assert r.status_code == 200
    assert r.data["count"] == 10
    assert len(queries) <= 4, [q["sql"] for q in queries]


def activate_cleanup_fixture(track, tmp_path):
    # Use real files and the production activation transition. Cleanup tests
    # start after decoding, so they do not require Bubblewrap or exercise it.
    job = claim_job()
    assert job is not None and job.version.track_id == track.pk
    store = storage()
    original = store.path(job.version.original_key)
    with wave.open(str(original), "rb") as source:
        sample_rate = source.getframerate()
        channels = source.getnchannels()
        bit_depth = source.getsampwidth() * 8
        metadata = {
            "codec": "pcm_s16le",
            "container": "wav",
            "duration": source.getnframes() / sample_rate,
            "sample_rate": sample_rate,
            "channels": channels,
            "bitrate": sample_rate * channels * bit_depth,
            "bit_depth": bit_depth,
        }
    rendition = tmp_path / "fixture-playback.mp3"
    bitrate = django_settings.NOCTA_AUDIO_BITRATE
    subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-i",
            str(original),
            "-ac",
            "2",
            "-ar",
            "44100",
            "-b:a",
            str(bitrate),
            "-threads",
            "1",
            "-y",
            str(rendition),
        ],
        check=True,
        capture_output=True,
    )
    key = f"playback/{job.version_id}-{job.lease_token}.mp3"
    size, checksum, _ = store.put_file(key, rendition)
    playback_metadata = {"codec": "mp3", "sample_rate": 44100, "channels": 2, "bitrate": bitrate}
    assert activate(job, metadata, key, [0.1, 0.1], size, checksum, "encoded", playback_metadata)
    asset = AudioAsset.objects.get(track=track)
    assert asset.state == asset.active_version.state == "ready"
    assert asset.active_version_id == job.version_id
    assert store.checksum(asset.original_key) == asset.active_version.sha256
    assert store.checksum(asset.playback_key) == asset.active_version.playback_sha256
    return asset


def test_delete_releases_quota_and_queues_storage_cleanup(tmp_path, settings):
    settings.MEDIA_ROOT = tmp_path / "media"
    owner = user()
    client = APIClient()
    client.force_authenticate(owner)
    track = Track.objects.create(owner=owner, title="Delete")
    upload(track, owner, make_file(tmp_path, "wav"))
    asset = activate_cleanup_fixture(track, tmp_path)
    version = asset.active_version
    keys = {asset.original_key, asset.playback_key}
    assert len(keys) == 2
    owner.refresh_from_db()
    assert owner.used_bytes == version.reserved_bytes > 0

    url = f"/api/v1/tracks/{track.pk}/"
    assert client.delete(url).status_code == 204
    assert client.get(url).status_code == 404
    assert client.delete(url).status_code == 404
    owner.refresh_from_db()
    assert owner.used_bytes == 0
    version.refresh_from_db()
    assert version.state == "cancelled" and version.reserved_bytes == 0
    assert set(StorageGarbage.objects.values_list("key", flat=True)) == keys
    store = storage()
    assert all(store.path(key).is_file() for key in keys)
    call_command("cleanup_media")
    call_command("cleanup_media")
    assert not StorageGarbage.objects.exists()
    assert not any(store.path(key).exists() for key in keys)


@pytest.mark.parametrize("failed", [False, True], ids=["queued", "processing-failed"])
def test_delete_upload_without_active_version(tmp_path, settings, failed):
    settings.MEDIA_ROOT = tmp_path / "media"
    owner = user()
    client = APIClient()
    client.force_authenticate(owner)
    track = Track.objects.create(owner=owner, title="Unprocessed audio")
    asset = upload(track, owner, make_file(tmp_path, "wav"))
    session = UploadSession.objects.get(track=track)
    version = session.version
    if failed:
        job = claim_job()
        assert job is not None and job.version_id == version.pk
        fail(job, terminal=True)
        asset.refresh_from_db()
        version.refresh_from_db()
        session.refresh_from_db()
        assert version.reserved_bytes == version.original_bytes
        assert session.error == "processing_failed"
    assert asset.state == version.state == session.state == ("failed" if failed else "queued")
    assert asset.active_version_id is None and not version.playback_key
    owner.refresh_from_db()
    assert owner.used_bytes == version.reserved_bytes > 0

    assert client.delete(f"/api/v1/tracks/{track.pk}/").status_code == 204
    owner.refresh_from_db()
    session.refresh_from_db()
    assert owner.used_bytes == session.reserved_bytes == 0
    assert session.state == "cancelled"
    assert list(StorageGarbage.objects.values_list("key", flat=True)) == [version.original_key]
    path = storage().path(version.original_key)
    assert path.is_file()
    assert cleanup()["files"] == 1
    assert not path.exists() and not StorageGarbage.objects.exists()


@pytest.mark.parametrize("received", [False, True], ids=["initialized", "staged"])
def test_delete_track_before_upload_completion(tmp_path, settings, received):
    settings.MEDIA_ROOT = tmp_path / "media"
    owner = user()
    client = APIClient()
    client.force_authenticate(owner)
    track = Track.objects.create(owner=owner, title="Incomplete upload")
    source = make_file(tmp_path, "wav")
    session = initiate(owner, track.pk, source.size)
    if received:
        session = receive(owner, session.pk, source)
        assert session.state == "uploaded"
        assert storage().path(session.staging_key).is_file()
    assert not AudioAsset.objects.filter(track=track).exists()
    owner.refresh_from_db()
    assert owner.used_bytes == session.reserved_bytes > 0

    url = f"/api/v1/tracks/{track.pk}/"
    assert client.delete(url).status_code == 204
    assert client.delete(url).status_code == 404
    owner.refresh_from_db()
    session.refresh_from_db()
    assert owner.used_bytes == session.reserved_bytes == 0
    assert session.state == "cancelled"
    expected = {session.staging_key, session.original_storage_key} if received else set()
    if received:
        # Completion may have promoted a source before a database rollback.
        assert not storage().path(session.original_storage_key).exists()
    assert set(StorageGarbage.objects.values_list("key", flat=True)) == expected
    assert cleanup()["files"] == len(expected)
    assert cleanup()["files"] == 0
    assert not StorageGarbage.objects.exists()
    if received:
        assert not storage().path(session.staging_key).exists()


def test_delete_replaced_audio_queues_all_versions_and_preserves_other_owner(tmp_path, settings):
    settings.MEDIA_ROOT = tmp_path / "media"
    owner, other = user(), user("other")
    client, other_client = APIClient(), APIClient()
    client.force_authenticate(owner)
    other_client.force_authenticate(other)
    track = Track.objects.create(owner=owner, title="Replacement", visibility="public")
    upload(track, owner, make_file(tmp_path, "wav"))
    first = activate_cleanup_fixture(track, tmp_path).active_version
    source = make_file(tmp_path, "wav")
    replacement = initiate(owner, track.pk, source.size, replace=True)
    receive(owner, replacement.pk, source)
    complete(owner, replacement.pk)
    assert AudioAsset.objects.get(track=track).active_version_id == first.pk
    second = activate_cleanup_fixture(track, tmp_path).active_version
    assert second.pk != first.pk
    assert set(track.media_versions.values_list("pk", flat=True)) == {first.pk, second.pk}

    source = make_file(tmp_path, "wav")
    pending = initiate(owner, track.pk, source.size, replace=True)
    pending = receive(owner, pending.pk, source)
    keys = {
        first.original_key,
        first.playback_key,
        second.original_key,
        second.playback_key,
        pending.staging_key,
    }
    assert len(keys) == 5
    other_track = Track.objects.create(owner=other, title="Retained audio")
    upload(other_track, other, make_file(tmp_path, "wav"))
    retained = activate_cleanup_fixture(other_track, tmp_path)
    owner.refresh_from_db()
    other.refresh_from_db()
    assert owner.used_bytes == first.reserved_bytes + second.reserved_bytes + pending.reserved_bytes
    other_used = other.used_bytes
    assert other_used == retained.active_version.reserved_bytes > 0

    url = f"/api/v1/tracks/{track.pk}/"
    assert other_client.delete(url).status_code in {403, 404}
    owner.refresh_from_db()
    assert owner.used_bytes == first.reserved_bytes + second.reserved_bytes + pending.reserved_bytes
    assert not StorageGarbage.objects.exists()
    # A stale queue item must never remove playback still referenced by a live version.
    StorageGarbage.objects.create(key=retained.playback_key)
    assert client.delete(url).status_code == 204
    assert client.delete(url).status_code == 404
    owner.refresh_from_db()
    other.refresh_from_db()
    assert owner.used_bytes == 0 and other.used_bytes == other_used
    assert set(StorageGarbage.objects.values_list("key", flat=True)) == keys | {
        pending.original_storage_key,
        retained.playback_key,
    }
    store = storage()
    assert all(store.path(key).is_file() for key in keys)
    assert not store.path(pending.original_storage_key).exists()
    assert cleanup() == {"uploads": 0, "versions": 0, "files": 6, "protected": 1}
    assert cleanup() == {"uploads": 0, "versions": 0, "files": 0, "protected": 1}
    assert not any(store.path(key).exists() for key in keys)
    assert list(StorageGarbage.objects.values_list("key", flat=True)) == [retained.playback_key]
    assert store.path(retained.playback_key).is_file()
    assert store.path(retained.original_key).is_file()


@pytest.mark.django_db(transaction=True)
def test_concurrent_quota_reservations(tmp_path, settings):
    settings.MEDIA_ROOT = tmp_path / "media"
    owner = user()
    first = Track.objects.create(owner=owner, title="First")
    second = Track.objects.create(owner=owner, title="Second")
    content = make_file(tmp_path, "wav").read()
    owner.quota_bytes = 1100000
    owner.save()

    def attempt(track_id):
        close_old_connections()
        try:
            u = get_user_model().objects.get(pk=owner.pk)
            t = Track.objects.get(pk=track_id)
            try:
                upload(t, u, SimpleUploadedFile("tone.wav", content))
                return "ok"
            except ValidationError:
                return "quota"
        finally:
            close_old_connections()

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(attempt, [first.pk, second.pk]))
    assert sorted(results) == ["ok", "quota"]
    owner.refresh_from_db()
    assert owner.used_bytes <= owner.quota_bytes
    assert AudioAsset.objects.count() == 1


@pytest.mark.django_db(transaction=True)
def test_concurrent_refresh_replay_is_rejected():
    from rest_framework_simplejwt.exceptions import TokenError

    from apps.accounts.serializers import LoginSerializer, RefreshSerializer

    owner = user()
    refresh = str(LoginSerializer.get_token(owner))

    def rotate(_):
        close_old_connections()
        try:
            serializer = RefreshSerializer(data={"refresh": refresh})
            try:
                serializer.is_valid(raise_exception=True)
                return "ok"
            except TokenError:
                return "replay"
        finally:
            close_old_connections()

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(rotate, [0, 1])) == ["ok", "replay"]


def test_auth_throttle(settings):
    from django.core.cache import cache
    from apps.accounts.throttles import AccountOperationThrottle

    cache.clear()
    original = AccountOperationThrottle.THROTTLE_RATES
    AccountOperationThrottle.THROTTLE_RATES = {**original, "auth": "1/hour"}
    try:
        c = APIClient()
        assert (
            c.post("/api/v1/auth/password-reset/", {"email": "absent@example.com"}).status_code
            == 202
        )
        assert (
            c.post("/api/v1/auth/password-reset/", {"email": "absent@example.com"}).status_code
            == 429
        )
    finally:
        AccountOperationThrottle.THROTTLE_RATES = original
        cache.clear()
