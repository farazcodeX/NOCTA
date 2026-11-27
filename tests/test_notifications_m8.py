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


PREFERENCES = "/api/v1/me/notification-preferences/"


def test_preferences_defaults_strict_schema_and_independent_sessions(alerts):
    c, owner, actor, _, _ = alerts
    from apps.social.models import NotificationPreference

    visitor = APIClient()
    assert visitor.get(PREFERENCES).status_code == 401
    assert visitor.patch(PREFERENCES, {"social": False}, format="json").status_code == 401
    assert c.get(PREFERENCES).data == {"social": True, "music": True}
    assert not NotificationPreference.objects.exists()
    for payload in (
        {},
        {"social": 0},
        {"music": "false"},
        {"social": None},
        {"email": False},
        {"user": str(owner.pk)},
    ):
        assert c.patch(PREFERENCES, payload, format="json").status_code == 400
    assert not NotificationPreference.objects.exists()
    assert c.patch(PREFERENCES, {"social": False}, format="json").data == {
        "social": False,
        "music": True,
    }
    visitor.force_authenticate(actor)
    assert visitor.get(PREFERENCES).data == {"social": False, "music": True}
    visitor.force_authenticate(owner)
    assert visitor.get(PREFERENCES).data == {"social": True, "music": True}
    assert visitor.patch(PREFERENCES, {"music": False}, format="json").data == {
        "social": True,
        "music": False,
    }
    assert c.get(PREFERENCES).data == {"social": False, "music": True}


def test_preferences_control_future_events_and_preserve_history(alerts):
    c, owner, actor, other, track = alerts
    services.follow(actor, owner.username)
    existing = Notification.objects.get()
    c.force_authenticate(owner)
    assert c.post(f"/api/v1/notifications/{existing.pk}/").status_code == 200
    existing.refresh_from_db()
    read_at = existing.read_at
    c.patch(PREFERENCES, {"social": False}, format="json")
    services.follow(other, owner.username)
    services.track_action(actor, track.pk, "like")
    services.track_action(actor, track.pk, "repost")
    services.create_comment(actor, track.pk, {"body": "Quiet"})
    assert list(Notification.objects.filter(recipient=owner).values_list("id", "read_at")) == [
        (existing.pk, read_at)
    ]
    assert c.get("/api/v1/notifications/").data["count"] == 1
    c.force_authenticate(actor)
    c.patch(PREFERENCES, {"music": False}, format="json")
    services.publication(owner, track)
    assert not Notification.objects.filter(recipient=actor, kind="publish_track").exists()
    assert Notification.objects.filter(recipient=other, kind="publish_track").exists()
    c.patch(PREFERENCES, {"music": True}, format="json")
    services.publication(owner, track)
    assert not Notification.objects.filter(recipient=actor, kind="publish_track").exists()
    playlist = Playlist.objects.create(owner=owner, title="Fresh", visibility="public")
    services.publication(owner, playlist)
    assert Notification.objects.filter(recipient=actor, kind="publish_playlist").exists()
    c.force_authenticate(owner)
    c.patch(PREFERENCES, {"social": True}, format="json")
    services.track_action(actor, track.pk, "like")  # Duplicate source action stays suppressed.
    services.create_comment(actor, track.pk, {"body": "New comment"})
    assert set(Notification.objects.filter(recipient=owner).values_list("kind", flat=True)) == {
        "follow",
        "comment",
    }


@pytest.mark.django_db(transaction=True)
def test_concurrent_first_preference_updates_preserve_both_fields(alerts):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    from django.db import connections

    c, _, actor, _, _ = alerts
    ready = Barrier(2)

    def update(category):
        client = APIClient()
        client.force_authenticate(actor)
        try:
            ready.wait(timeout=5)
            return client.patch(PREFERENCES, {category: False}, format="json").status_code
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert list(pool.map(update, ("social", "music"))) == [200, 200]
    assert c.get(PREFERENCES).data == {"social": False, "music": False}
