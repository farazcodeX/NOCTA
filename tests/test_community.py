import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

from apps.audio.models import AudioAsset
from apps.catalog.models import Track
from apps.moderation.models import ModerationAction
from tests.moderation_helpers import authenticate_staff
from apps.social.models import Comment, Follow, Like, Repost

pytestmark = pytest.mark.django_db


@pytest.fixture
def community():
    User = get_user_model()
    owner = User.objects.create_user(username="creator", email="creator@example.com", verified=True)
    listener = User.objects.create_user(username="listener", email="listener@example.com")
    staff = User.objects.create_user(username="staff", email="staff@example.com", is_staff=True)
    track = Track.objects.create(
        owner=owner,
        title="Moon Song",
        genre="ambient",
        status="published",
        visibility="public",
        tags=["night"],
    )
    AudioAsset.objects.create(
        track=track,
        original_key="not-used",
        original_bytes=0,
        reserved_bytes=0,
        duration=100,
        codec="mp3",
        sample_rate=44100,
        state="ready",
    )
    c = APIClient()
    c.force_authenticate(listener)
    return c, owner, listener, staff, track


def test_discovery_search_and_privacy(community):
    c, owner, listener, staff, track = community
    assert c.get("/api/v1/discovery/?mode=recent").data["count"] == 1
    Like.objects.create(user=listener, track=track)
    for mode in ["popular", "trending"]:
        r = c.get("/api/v1/discovery/?mode=" + mode)
        assert r.status_code == 200, r.data
        assert r.data["results"][0]["id"] == str(track.pk)
    assert c.get("/api/v1/tracks/?search=moon&genre=ambient&tag=night").data["count"] == 1
    assert c.get("/api/v1/tracks/?search=nomatch").data["count"] == 0
    track.visibility = "private"
    track.save()
    assert c.get("/api/v1/tracks/?search=moon").data["count"] == 0
    assert c.get("/api/v1/discovery/").data["count"] == 0


def test_social_idempotency_feed_and_comments(community):
    c, owner, listener, staff, track = community
    base = f"/api/v1/tracks/{track.pk}/"
    for action, model in [("like", Like), ("repost", Repost)]:
        for _ in range(2):
            assert c.put(base + action + "/").status_code == 204
        assert model.objects.count() == 1
    assert c.put("/api/v1/users/listener/follow/").status_code == 400
    for _ in range(2):
        assert c.put("/api/v1/users/creator/follow/").status_code == 204
    assert Follow.objects.count() == 1
    assert c.post(base + "comments/", {"body": "great", "timestamp": 20}).status_code == 201
    assert c.post(base + "comments/", {"body": "bad", "timestamp": 101}).status_code == 400
    comment = Comment.objects.get()
    c.force_authenticate(owner)
    assert c.delete(f"/api/v1/comments/{comment.pk}/").status_code == 403
    c.force_authenticate(listener)
    assert c.get("/api/v1/feed/").data["count"] == 3
    assert c.get(base + "share/").status_code == 200
    track.visibility = "private"
    track.save()
    assert c.get("/api/v1/feed/").data["count"] == 0
    assert c.get(base + "share/").status_code == 404
    for action, model in [("like", Like), ("repost", Repost)]:
        assert c.delete(base + action + "/").status_code == 204
        assert model.objects.count() == 0


def test_reports_moderation_and_suspension(community):
    c, owner, listener, staff, track = community
    data = {"track": str(track.pk), "reason": "copyright", "details": "Unauthorized copy"}
    assert c.post("/api/v1/reports/", data).status_code == 400
    data.update(contact_email="rights@example.com", rights_statement="I own the recording")
    r = c.post("/api/v1/reports/", data)
    assert r.status_code == 201, r.data
    url = f"/api/v1/reports/{r.data['id']}/resolve/"
    assert c.post(url, {"action": "takedown", "note": "confirmed"}).status_code == 403
    authenticate_staff(c, staff)
    assert c.post(url, {"action": "takedown", "note": "confirmed"}).status_code == 200
    assert ModerationAction.objects.count() == 1
    assert c.post(url, {"action": "resolve", "note": "again"}).status_code == 400
    c.force_authenticate(listener)
    assert c.get(f"/api/v1/tracks/{track.pk}/").status_code == 404
    r = c.post(
        "/api/v1/reports/",
        {"account": str(owner.pk), "reason": "abuse", "details": "Repeated abuse"},
    )
    assert r.status_code == 201
    authenticate_staff(c, staff)
    assert (
        c.post(
            f"/api/v1/reports/{r.data['id']}/resolve/", {"action": "suspend", "note": "reviewed"}
        ).status_code
        == 200
    )
    owner.refresh_from_db()
    assert not owner.is_active
