from tests.rights_helpers import attest_current
import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

from apps.catalog.models import Track
from apps.audio.models import AudioAsset


def ready_asset(track):
    # Metadata-only boundary fixture: no fake audio/file or streaming claim.
    return AudioAsset.objects.create(
        track=track,
        original_key="fixture-original/" + str(track.pk),
        playback_key="fixture-derivative/" + str(track.pk),
        original_bytes=0,
        reserved_bytes=0,
        duration=1,
        codec="mp3",
        sample_rate=44100,
        state="ready",
    )


pytestmark = pytest.mark.django_db


@pytest.fixture
def owner():
    return get_user_model().objects.create_user(
        username="owner", email="o@example.com", verified=True
    )


@pytest.fixture
def other():
    return get_user_model().objects.create_user(
        username="other", email="x@example.com", verified=True
    )


@pytest.fixture
def client(owner):
    c = APIClient()
    c.force_authenticate(owner)
    return c


def test_track_crud_and_visibility(client, owner, other):
    r = client.post(
        "/api/v1/tracks/", {"title": "Private", "tags": ["Rock", "rock"]}, format="json"
    )
    assert r.status_code == 201, r.data
    url = "/api/v1/tracks/" + str(r.data["id"]) + "/"
    assert r.data["tags"] == ["rock"]
    client.force_authenticate(other)
    assert client.get(url).status_code == 404
    client.force_authenticate(owner)
    assert client.patch(url, {"visibility": "public", "status": "published"}).status_code == 400
    ready_asset(Track.objects.get(pk=r.data["id"]))
    attest_current(client, url)
    assert client.patch(url, {"visibility": "public", "status": "published"}).status_code == 200
    client.force_authenticate(other)
    assert client.get(url).status_code == 200
    assert client.patch(url, {"title": "stolen"}).status_code == 403
    assert client.delete(url).status_code == 403
    client.force_authenticate(owner)
    assert client.delete(url).status_code == 204


def test_playlist_order_collaboration_and_hidden_tracks(client, owner, other):
    a = Track.objects.create(owner=owner, title="a", visibility="public", status="published")
    ready_asset(a)
    b = Track.objects.create(owner=owner, title="b")
    r = client.post("/api/v1/playlists/", {"title": "Library", "visibility": "public"})
    assert r.status_code == 201
    base = "/api/v1/playlists/" + str(r.data["id"]) + "/"
    assert (
        client.put(
            base + "items/", {"revision": 0, "tracks": [str(b.pk), str(a.pk)]}, format="json"
        ).status_code
        == 200
    )
    assert (
        client.put(base + "items/", {"revision": 0, "tracks": []}, format="json").status_code == 409
    )
    assert (
        client.put(
            base + "items/", {"revision": 1, "tracks": [str(a.pk), str(a.pk)]}, format="json"
        ).status_code
        == 400
    )
    assert (
        client.put(base + "collaborators/", {"user": str(other.pk)}, format="json").status_code
        == 204
    )
    client.force_authenticate(other)
    assert client.get(base).data["tracks"] == [str(a.pk)]
    assert (
        client.put(
            base + "items/", {"revision": 1, "tracks": [str(b.pk)]}, format="json"
        ).status_code
        == 400
    )
    assert (
        client.put(
            base + "items/", {"revision": 1, "tracks": [str(a.pk)]}, format="json"
        ).status_code
        == 200
    )
    assert client.delete(base).status_code == 403
    client.force_authenticate(owner)
    assert client.delete(base).status_code == 204


def test_unverified_upload_metadata_blocked(client, owner):
    owner.verified = False
    owner.save()
    assert client.post("/api/v1/tracks/", {"title": "Denied"}).status_code == 403
