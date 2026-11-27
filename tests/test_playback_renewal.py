from concurrent.futures import ThreadPoolExecutor
from urllib.parse import parse_qs, urlsplit

import pytest
from django.core import signing
from django.core.cache import cache
from django.db import connections
from rest_framework.settings import api_settings
from rest_framework.test import APIClient
from rest_framework.throttling import ScopedRateThrottle

from apps.accounts.serializers import LoginSerializer
from apps.accounts.models import User
from apps.audio.models import AudioAsset
from apps.catalog.models import Track

pytestmark = pytest.mark.django_db


@pytest.fixture
def playback(tmp_path, settings, monkeypatch):
    settings.MEDIA_ROOT = tmp_path
    (tmp_path / "sample.mp3").write_bytes(bytes(range(64)))
    owner = User.objects.create_user(username="listener", email="listener@example.test")
    track = Track.objects.create(owner=owner, title="Private fixture")
    AudioAsset.objects.create(
        track=track, state="ready", playback_key="sample.mp3", original_bytes=64, reserved_bytes=64
    )
    client = APIClient()
    client.credentials(
        HTTP_AUTHORIZATION="Bearer " + str(LoginSerializer.get_token(owner).access_token)
    )
    now = [signing.time.time()]
    monkeypatch.setattr(signing.time, "time", lambda: now[0])
    monkeypatch.setattr(ScopedRateThrottle, "timer", staticmethod(lambda: now[0]))
    cache.clear()
    yield client, f"/api/v1/tracks/{track.pk}/playback-ticket/", now, owner
    cache.clear()


def test_legacy_start_requests_exhaust_account_budget(playback, settings):
    client, endpoint, now, owner = playback
    starts = int(api_settings.DEFAULT_THROTTLE_RATES["playback_ticket"].split("/")[0])
    ttl = settings.NOCTA_PLAYBACK_TTL
    interval = ttl - min(10, ttl / 5)
    for _ in range(starts):
        assert client.post(endpoint).status_code == 200
        now[0] += interval
    assert client.post(endpoint).status_code == 429
    second_session = APIClient()
    second_session.credentials(
        HTTP_AUTHORIZATION="Bearer " + str(LoginSerializer.get_token(owner).access_token)
    )
    assert second_session.post(endpoint, REMOTE_ADDR="192.0.2.12").status_code == 429


def proof(response):
    return {"ticket": parse_qs(urlsplit(response.data["url"]).query)["ticket"][0]}


def test_long_session_has_separate_bounded_renewal_budget(playback, settings):
    client, endpoint, now, _ = playback
    ttl = settings.NOCTA_PLAYBACK_TTL
    interval = ttl - min(10, ttl / 5)
    start_budget = int(api_settings.DEFAULT_THROTTLE_RATES["playback_ticket"].split("/")[0])
    renewal_budget = int(
        api_settings.DEFAULT_THROTTLE_RATES["playback_ticket_renewal"].split("/")[0]
    )
    current = client.post(endpoint)
    assert current.status_code == 200
    for _ in range(start_budget - 1):
        assert client.post(endpoint).status_code == 200
    for iteration in range(renewal_budget):
        if iteration < renewal_budget - 3:
            now[0] += interval
        current = client.post(endpoint, proof(current), format="json")
        assert current.status_code == 200
        assert current.data["expires_in"] == ttl
    assert client.post(endpoint).status_code == 429
    assert client.post(endpoint, proof(current), format="json").status_code == 429


@pytest.mark.django_db(transaction=True)
def test_expiry_and_renewal_preserve_stream_and_range_contract(playback, settings):
    client, endpoint, now, _ = playback
    ttl = settings.NOCTA_PLAYBACK_TTL
    first = client.post(endpoint)
    old_url = first.data["url"]
    visitor = APIClient()
    active = visitor.get(old_url, HTTP_RANGE="bytes=3-7")
    assert active.status_code == 206 and active["Content-Range"] == "bytes 3-7/64"
    assert active["Content-Length"] == "5"
    now[0] += ttl - 2
    renewed = client.post(endpoint, proof(first), format="json")
    assert renewed.status_code == 200
    assert visitor.head(old_url).status_code == 200
    now[0] += 4
    assert b"".join(active.streaming_content) == bytes(range(3, 8))
    active.close()
    assert visitor.get(old_url, HTTP_RANGE="bytes=8-").status_code == 401
    assert visitor.head(old_url).status_code == 401
    grace = client.post(endpoint, proof(first), format="json")
    assert grace.status_code == 200
    url = grace.data["url"]
    head = visitor.head(url, HTTP_RANGE="bytes=3-7")
    assert head.status_code == 200 and head["Content-Length"] == "64"
    assert not list(head.streaming_content)
    full = visitor.get(url, HTTP_IF_RANGE='"changed"', HTTP_RANGE="bytes=3-7")
    assert full.status_code == 200 and b"".join(full.streaming_content) == bytes(range(64))
    full.close()
    bad_range = visitor.get(url, HTTP_RANGE="bytes=64-")
    assert bad_range.status_code == 416 and bad_range["Content-Range"] == "bytes */64"
    now[0] += ttl
    assert client.post(endpoint, proof(first), format="json").status_code == 400


def test_renewal_requires_same_live_session_track_and_current_visibility(playback):
    client, endpoint, _, owner = playback
    first = client.post(endpoint)
    assert first.status_code == 200
    visitor = APIClient()
    another = APIClient()
    another.credentials(
        HTTP_AUTHORIZATION="Bearer " + str(LoginSerializer.get_token(owner).access_token)
    )
    assert visitor.post(endpoint, proof(first), format="json").status_code == 401
    assert another.post(endpoint, proof(first), format="json").status_code == 400
    wrong = Track.objects.create(owner=owner, title="Other private fixture")
    AudioAsset.objects.create(
        track=wrong, state="ready", original_bytes=64, reserved_bytes=64, playback_key="sample.mp3"
    )
    assert (
        client.post(
            f"/api/v1/tracks/{wrong.pk}/playback-ticket/", proof(first), format="json"
        ).status_code
        == 400
    )
    track = Track.objects.get(owner=owner, title="Private fixture")
    Track.objects.filter(pk=track.pk).update(taken_down=True)
    assert client.post(endpoint, proof(first), format="json").status_code in {403, 404}
    assert visitor.get(first.data["url"]).status_code in {403, 404}
    Track.objects.filter(pk=track.pk).update(taken_down=False)
    assert client.post("/api/v1/auth/logout-current/").status_code == 204
    assert client.post(endpoint, proof(first), format="json").status_code == 401
    assert visitor.get(first.data["url"]).status_code == 401


def test_nginx_handoff_occurs_only_after_ticket_and_range_checks(playback, settings):
    settings.NOCTA_DELIVERY = "nginx"
    client, endpoint, now, _ = playback
    first = client.post(endpoint)
    url = first.data["url"]
    anonymous = APIClient()
    assert anonymous.get(url, HTTP_RANGE="bytes=2-4")["X-Accel-Redirect"].startswith("/_protected/")
    assert anonymous.head(url)["X-Accel-Redirect"].startswith("/_protected_head/")
    invalid = anonymous.get(url, HTTP_RANGE="bytes=bad")
    assert invalid.status_code == 416 and "X-Accel-Redirect" not in invalid
    now[0] += settings.NOCTA_PLAYBACK_TTL + 1
    expired = anonymous.get(url, HTTP_RANGE="bytes=2-4")
    assert expired.status_code == 401 and "X-Accel-Redirect" not in expired


@pytest.mark.django_db(transaction=True)
def test_concurrent_same_session_proof_stays_bound_to_one_track(playback):
    client, endpoint, _, _ = playback
    issued = client.post(endpoint)
    assert issued.status_code == 200
    prior = proof(issued)
    credentials = client._credentials

    def renew(_):
        member = APIClient()
        member.credentials(**credentials)
        try:
            response = member.post(endpoint, prior, format="json")
            return response.status_code, response.data["url"]
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as workers:
        first, second = workers.map(renew, range(2))
    # Under a fixed signing second both valid results name the same capability.
    assert first == second
    assert first[0] == 200 and first[1].startswith(endpoint.replace("playback-ticket/", "stream/"))
