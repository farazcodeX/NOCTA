import json
import hashlib
from datetime import timedelta
from unittest.mock import patch

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import AccountChallenge
from apps.audio.models import AudioAsset, ProcessingJob
from apps.audio.services import process_one
from apps.catalog.models import Track
from tests.test_audio import make_file

from tests.rights_helpers import declaration

pytestmark = pytest.mark.django_db


@pytest.fixture
def fixture(tmp_path, settings):
    settings.MEDIA_ROOT = tmp_path / "media"
    user = get_user_model().objects.create_user(
        username="edge", email="edge@example.com", verified=True
    )
    c = APIClient()
    c.force_authenticate(user)
    t = Track.objects.create(owner=user, title="Edge", visibility="public", status="published")
    url = f"/api/v1/tracks/{t.pk}/"
    assert (
        c.post(
            url + "audio/",
            {"file": make_file(tmp_path, "wav"), "rights_declaration": json.dumps(declaration())},
        ).status_code
        == 202
    )
    assert process_one()
    return c, user, t, url


@pytest.mark.parametrize(
    "header",
    [
        "bytes=",
        "items=0-1",
        "bytes=10-1",
        "bytes=-0",
        "bytes=0-1,3-4",
        "bytes=999999999-",
        "bytes=bad",
    ],
)
def test_invalid_ranges(fixture, header):
    c, _, _, url = fixture
    r = c.get(url + "stream/", HTTP_RANGE=header)
    assert r.status_code == 416
    assert r["Content-Range"].startswith("bytes */")


@pytest.mark.parametrize("header", ["bytes=0-", "bytes=0-99999999", "bytes=-99999999"])
def test_full_ranges(fixture, header):
    c, _, _, url = fixture
    r = c.get(url + "stream/", HTTP_RANGE=header)
    assert r.status_code == 206
    assert len(b"".join(r.streaming_content)) == int(r["Content-Length"])


def test_if_range_and_production_delegation(fixture, settings):
    c, user, t, url = fixture
    r = c.get(url + "stream/", HTTP_RANGE="bytes=0-9", HTTP_IF_RANGE='"stale"')
    assert r.status_code == 200
    assert len(b"".join(r.streaming_content)) > 10
    settings.NOCTA_DELIVERY = "nginx"
    r = c.get(url + "stream/")
    assert r.status_code == 200
    assert r["X-Accel-Redirect"].startswith("/_protected/playback/")
    assert r.content == b""
    t.visibility = "private"
    t.save()
    c.force_authenticate(None)
    assert c.get(url + "stream/").status_code == 404


def test_worker_failure_attempt_limit(fixture, tmp_path):
    c, user, t, url = fixture
    # Exercise initial-job failure; a replacement failure must preserve ready audio.
    assert c.delete(url + "audio/").status_code == 204
    assert (
        c.post(
            url + "audio/",
            {"file": make_file(tmp_path, "wav"), "rights_declaration": json.dumps(declaration())},
        ).status_code
        == 202
    )
    asset = AudioAsset.objects.get(track=t)
    ProcessingJob.objects.filter(asset=asset).update(state="queued", attempts=0)
    with patch("apps.audio.services.subprocess.run", side_effect=OSError("unavailable")):
        for _ in range(3):
            assert process_one()
    asset.refresh_from_db()
    job = asset.job
    assert asset.state == job.state == "failed"
    assert job.attempts == 3
    assert job.error == "processing_failed"
    assert not process_one()


def test_expired_challenge_and_private_library():
    u = get_user_model().objects.create_user(username="expired", email="exp@example.com")
    AccountChallenge.objects.create(
        user=u,
        digest=hashlib.sha256(b"token").hexdigest(),
        purpose="verify",
        expires_at=timezone.now() - timedelta(seconds=1),
    )
    c = APIClient()
    assert c.post("/api/v1/auth/verification/confirm/", {"token": "token"}).status_code == 400
    assert c.get("/api/v1/me/likes/").status_code == 401
    assert c.get("/api/v1/feed/").status_code == 401
    assert c.get("/api/v1/tracks/?search=" + "x" * 201).status_code == 400


def test_discovery_artists_playlists_and_social_lists(fixture):
    c, user, t, url = fixture
    assert c.get("/api/v1/discovery/artists/").data["count"] == 1
    assert (
        c.post("/api/v1/playlists/", {"title": "Public", "visibility": "public"}).status_code == 201
    )
    assert c.get("/api/v1/discovery/playlists/").data["count"] == 1
    assert c.get("/api/v1/users/edge/followers/").data["count"] == 0
    assert c.get("/api/v1/users/edge/following/").data["count"] == 0
    assert c.put(url + "like/").status_code == 204
    assert c.get("/api/v1/me/likes/").data["count"] == 1
    assert c.get("/api/v1/users/edge/activity/").data["count"] == 1


def test_scoped_playback_ticket_and_revocation(fixture):
    c, u, t, url = fixture
    t.visibility = "private"
    t.save()
    from apps.accounts.serializers import LoginSerializer

    c.force_authenticate(u, token=LoginSerializer.get_token(u).access_token)
    response = c.post(url + "playback-ticket/")
    assert response.status_code == 200
    assert response.data["expires_in"] == 60
    ticket_url = response.data["url"]
    c.force_authenticate(None)
    stream = c.get(ticket_url, HTTP_RANGE="bytes=0-9")
    assert stream.status_code == 206
    assert len(b"".join(stream.streaming_content)) == 10
    assert (
        c.get(ticket_url.replace(str(t.pk), "00000000-0000-0000-0000-000000000000")).status_code
        == 401
    )
    u.token_version += 1
    u.save()
    assert c.get(ticket_url).status_code == 401


def test_playback_ticket_expiry(fixture):
    c, u, t, url = fixture
    from apps.accounts.serializers import LoginSerializer

    c.force_authenticate(u, token=LoginSerializer.get_token(u).access_token)
    ticket_url = c.post(url + "playback-ticket/").data["url"]
    c.force_authenticate(None)
    import time

    with patch("django.core.signing.time.time", return_value=time.time() + 120):
        assert c.get(ticket_url).status_code == 401


def test_head_ignores_range_per_http_semantics(fixture):
    c, _, _, url = fixture
    response = c.head(url + "stream/", HTTP_RANGE="bytes=0-9")
    assert response.status_code == 200
    assert int(response["Content-Length"]) > 10
    assert "Content-Range" not in response


def test_artist_discovery_excludes_own_taken_down_music(fixture):
    c, u, t, url = fixture
    assert c.get("/api/v1/discovery/artists/").data["count"] == 1
    t.taken_down = True
    t.save()
    assert c.get("/api/v1/discovery/artists/").data["count"] == 0
