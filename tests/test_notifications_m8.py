import pytest
from django.contrib.auth import get_user_model
from django.db import connection, transaction
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from rest_framework.test import APIClient
from apps.audio.models import AudioAsset
from apps.catalog.models import Track, Playlist
from apps.social import services
from apps.social.models import Notification

pytestmark = pytest.mark.django_db


@pytest.fixture
def alerts():
    users = get_user_model()
    owner = users.objects.create_user(
        username="m8_owner", email="owner@example.test", verified=True
    )
    actor = users.objects.create_user(
        username="m8_actor", email="actor@example.test", verified=True
    )
    other = users.objects.create_user(
        username="m8_other", email="other@example.test", verified=True
    )
    track = Track.objects.create(
        owner=owner,
        title="Quiet hours",
        status="published",
        visibility="public",
        published_at=timezone.now(),
    )
    AudioAsset.objects.create(
        track=track,
        original_key="fixture",
        original_bytes=1,
        reserved_bytes=1,
        duration=30,
        codec="mp3",
        sample_rate=44100,
        state="ready",
    )
    client = APIClient()
    client.force_authenticate(actor)
    return client, owner, actor, other, track


def test_real_events_recipients_presentation_filters_and_order(alerts):
    c, owner, actor, _, track = alerts
    services.follow(actor, owner.username)
    services.track_action(actor, track.pk, "like")
    services.track_action(actor, track.pk, "repost")
    services.create_comment(
        actor, track.pk, {"body": "Wonderful", "offset_ms": 1000, "timestamp": 1}
    )
    services.publication(owner, track)
    playlist = Playlist.objects.create(
        owner=owner, title="Night collection", visibility="public", published_at=timezone.now()
    )
    services.publication(owner, playlist)
    assert Notification.objects.filter(recipient=owner).count() == 4
    assert Notification.objects.filter(recipient=actor).count() == 2
    music = c.get("/api/v1/notifications/?category=music")
    assert music.status_code == 200 and music.data["count"] == 2
    assert music.data["results"][0]["playlist"] == playlist.pk
    assert music.data["results"][0]["target_title"] == "Night collection"
    assert music.data["results"][0]["actor_display_name"] == owner.username
    assert "email" not in str(music.data)
    c.force_authenticate(owner)
    rows = c.get("/api/v1/notifications/?category=social").data
    assert rows["count"] == 4
    assert rows["results"][0]["comment_offset_ms"] == 1000
    assert c.get("/api/v1/notifications/?status=invalid").status_code == 400
    assert c.get("/api/v1/notifications/?category=invalid").status_code == 400
    assert c.get("/api/v1/notifications/?category=music").data["count"] == 0
    assert rows["results"][0]["kind"] == "comment"


def test_read_all_cutoff_ownership_and_idempotence(alerts):
    c, owner, actor, other, track = alerts
    services.follow(actor, owner.username)
    first = Notification.objects.get()
    cutoff = timezone.now()
    services.track_action(actor, track.pk, "like")
    services.follow(actor, other.username)
    c.force_authenticate(owner)
    response = c.post(
        "/api/v1/notifications/read-all/", {"before": cutoff.isoformat()}, format="json"
    )
    assert response.data == {"count": 1}
    assert c.get("/api/v1/notifications/?status=read").data["count"] == 1
    assert c.get("/api/v1/notifications/?status=unread").data["count"] == 1
    assert Notification.objects.filter(recipient=other, read_at__isnull=True).count() == 1
    assert (
        c.post(
            "/api/v1/notifications/read-all/", {"before": cutoff.isoformat()}, format="json"
        ).data["count"]
        == 0
    )
    assert c.post("/api/v1/notifications/read-all/", {}, format="json").status_code == 400
    c.force_authenticate(other)
    for method in [c.get, c.post, c.delete]:
        assert method(f"/api/v1/notifications/{first.pk}/").status_code == 404
    c.force_authenticate(None)
    assert c.get("/api/v1/notifications/").status_code == 401
    assert (
        c.post(
            "/api/v1/notifications/read-all/", {"before": cutoff.isoformat()}, format="json"
        ).status_code
        == 401
    )


def test_publication_deduplicated_atomic_and_current_visibility(alerts):
    c, owner, actor, _, track = alerts
    services.follow(actor, owner.username)
    services.publication(owner, track)
    services.publication(owner, track)
    assert Notification.objects.filter(kind="publish_track").count() == 1
    assert c.get("/api/v1/notifications/").data["count"] == 1
    services.follow(actor, owner.username, remove=True)
    assert c.get("/api/v1/notifications/").data["count"] == 0
    services.follow(actor, owner.username)
    track.visibility = "private"
    track.save()
    assert c.get("/api/v1/notifications/unread-count/").data["count"] == 0
    track.visibility = "public"
    track.save()
    owner.private = True
    owner.save()
    assert c.get("/api/v1/notifications/").data["count"] == 0


@pytest.mark.parametrize("target", ["actor", "track", "comment", "playlist"])
def test_deleted_targets_do_not_leak_stale_payloads(alerts, target):
    c, owner, actor, _, track = alerts
    services.follow(actor, owner.username)
    if target == "playlist":
        obj = Playlist.objects.create(
            owner=owner, title="Gone", visibility="public", published_at=timezone.now()
        )
        services.publication(owner, obj)
        c.force_authenticate(actor)
    else:
        obj = services.create_comment(actor, track.pk, {"body": "A note"})
        c.force_authenticate(owner)
        if target == "actor":
            obj = actor
        elif target == "track":
            obj = track
    obj.delete()
    rows = c.get("/api/v1/notifications/")
    assert rows.status_code == 200
    assert not any(row["kind"] in ["comment", "publish_playlist"] for row in rows.data["results"])


def test_publication_fanout_rolls_back_with_transaction(alerts):
    c, owner, actor, _, track = alerts
    services.follow(actor, owner.username)
    with pytest.raises(RuntimeError):
        with transaction.atomic():
            services.publication(owner, track)
            raise RuntimeError("abort publication")
    assert not Notification.objects.filter(kind="publish_track").exists()


def test_notification_pagination_has_bounded_queries(alerts):
    c, owner, actor, _, track = alerts
    for index in range(15):
        services.create_comment(actor, track.pk, {"body": f"Note {index}"})
    c.force_authenticate(owner)
    with CaptureQueriesContext(connection) as queries:
        response = c.get("/api/v1/notifications/?page_size=12")
        assert response.data["count"] == 15 and len(response.data["results"]) == 12
    assert len(queries) <= 5
    page2 = c.get("/api/v1/notifications/?page_size=12&page=2")
    assert len(page2.data["results"]) == 3
    assert not (
        {r["id"] for r in response.data["results"]} & {r["id"] for r in page2.data["results"]}
    )
