import io
from concurrent.futures import ThreadPoolExecutor

import pytest
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import close_old_connections, connection
from django.test.utils import CaptureQueriesContext
from PIL import Image
from rest_framework.exceptions import ValidationError
from rest_framework.test import APIClient

from apps.accounts.email_delivery import process_one as process_email
from apps.audio.models import AudioAsset, StorageGarbage
from apps.audio.services import process_one, upload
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


def test_delete_releases_quota_and_queues_storage_cleanup(tmp_path, settings):
    settings.MEDIA_ROOT = tmp_path / "media"
    owner = user()
    c = APIClient()
    c.force_authenticate(owner)
    track = Track.objects.create(owner=owner, title="Delete")
    upload(track, owner, make_file(tmp_path, "wav"))
    assert process_one()
    assert c.delete(f"/api/v1/tracks/{track.pk}/").status_code == 204
    assert c.get(f"/api/v1/tracks/{track.pk}/").status_code == 404
    owner.refresh_from_db()
    assert owner.used_bytes == 0
    assert StorageGarbage.objects.count() == 2
    from django.core.management import call_command

    call_command("cleanup_media")
    assert StorageGarbage.objects.count() == 0
    assert not list(settings.MEDIA_ROOT.rglob("*.mp3"))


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
    from rest_framework.throttling import ScopedRateThrottle

    cache.clear()
    original = ScopedRateThrottle.THROTTLE_RATES
    ScopedRateThrottle.THROTTLE_RATES = {**original, "auth": "1/hour"}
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
        ScopedRateThrottle.THROTTLE_RATES = original
        cache.clear()
