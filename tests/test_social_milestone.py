from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from unittest.mock import patch
from urllib.parse import urlsplit
import pytest
from tests.rights_helpers import attest_current
from django.contrib.auth import get_user_model
from django.db import connection, close_old_connections, transaction
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from rest_framework.test import APIClient
from apps.accounts.serializers import LoginSerializer
from apps.accounts.models import AuthSession
from apps.audio.models import AudioAsset
from apps.catalog.models import Track, Playlist
from apps.discovery.models import PlayCredit, TrackDailyStats
from apps.social.models import Follow, Like, Repost, Comment, Activity, Notification
from apps.social import services

pytestmark = pytest.mark.django_db


@pytest.fixture
def social():
    U = get_user_model()
    owner = U.objects.create_user(
        username="socialowner", email="socialowner@example.com", verified=True
    )
    actor = U.objects.create_user(
        username="socialactor", email="socialactor@example.com", verified=True
    )
    other = U.objects.create_user(
        username="socialother", email="socialother@example.com", verified=True
    )
    t = Track.objects.create(
        owner=owner,
        title="Real track",
        genre="ambient",
        visibility="public",
        status="published",
        published_at=timezone.now(),
    )
    AudioAsset.objects.create(
        track=t,
        original_key="fixture",
        original_bytes=1,
        reserved_bytes=1,
        duration=20,
        codec="mp3",
        sample_rate=44100,
        state="ready",
    )
    c = APIClient()
    c.force_authenticate(actor)
    return c, owner, actor, other, t


def path(t, action):
    return f"/api/v1/tracks/{t.pk}/{action}/"


def test_follow_idempotency_counts_unfollow_and_no_self(social):
    c, owner, actor, _, t = social
    url = f"/api/v1/users/{owner.username}/follow/"
    assert c.put(url, {"follower": owner.pk}).status_code == 204
    assert c.put(url).status_code == 204
    assert Follow.objects.get().follower_id == actor.pk
    assert Notification.objects.count() == 1
    profile = c.get(f"/api/v1/users/{owner.username}/").data
    assert profile["social"] == {"followers_count": 1, "following_count": 0, "following": True}
    c.force_authenticate(owner)
    assert c.get("/api/v1/notifications/unread-count/").data["count"] == 1
    c.force_authenticate(actor)
    assert c.delete(url).status_code == 204
    assert c.delete(url).status_code == 204
    assert c.put("/api/v1/users/socialactor/follow/").status_code == 400
    assert c.put("/api/v1/users/missing/follow/").status_code == 404


@pytest.mark.parametrize("kind", ["like", "repost"])
def test_interaction_idempotency_summary_notification_and_undo(social, kind):
    c, owner, actor, _, t = social
    url = path(t, kind)
    assert c.put(url, {"user": owner.pk, "count": 10000}).status_code == 204
    assert c.put(url).status_code == 204
    model = Like if kind == "like" else Repost
    assert model.objects.count() == 1
    assert Activity.objects.count() == 1
    assert Notification.objects.count() == 1
    data = c.get(f"/api/v1/tracks/{t.pk}/").data["social"]
    assert data["likes_count" if kind == "like" else "reposts_count"] == 1
    assert data["liked" if kind == "like" else "reposted"] is True
    assert PlayCredit.objects.count() == 0 and TrackDailyStats.objects.count() == 0
    assert c.delete(url).status_code == 204
    assert c.delete(url).status_code == 204
    assert not model.objects.exists() and not Activity.objects.exists()
    assert Track.objects.filter(pk=t.pk).exists()
    assert c.put(url).status_code == 204
    assert Notification.objects.count() == 1


@pytest.mark.parametrize(
    "change", ["private", "draft", "deleted", "taken_down", "unready", "inactive", "private_owner"]
)
@pytest.mark.parametrize("kind", ["like", "repost", "comments"])
def test_ineligible_content_cannot_receive_actions(social, change, kind):
    c, owner, actor, _, t = social
    if change in {"private", "draft"}:
        setattr(t, "visibility" if change == "private" else "status", change)
        t.save()
    elif change in {"deleted", "taken_down"}:
        setattr(t, change, True)
        t.save()
    elif change == "unready":
        AudioAsset.objects.filter(track=t).update(state="queued")
    else:
        setattr(
            owner,
            "is_active" if change == "inactive" else "private",
            False if change == "inactive" else True,
        )
        owner.save()
    r = c.post(path(t, kind), {"body": "No leak"}) if kind == "comments" else c.put(path(t, kind))
    assert r.status_code == 404, r.data
    assert Notification.objects.count() == 0


@pytest.mark.parametrize("private", [True, False])
def test_private_inactive_profiles_and_relationship_lists(social, private):
    c, owner, actor, _, t = social
    if private:
        owner.private = True
    else:
        owner.is_active = False
    owner.save()
    for route in ["follow", "followers", "following", "activity"]:
        r = (
            c.put(f"/api/v1/users/{owner.username}/{route}/")
            if route == "follow"
            else c.get(f"/api/v1/users/{owner.username}/{route}/")
        )
        assert r.status_code == 404
    assert not Follow.objects.exists()


def test_comments_lifecycle_units_and_idempotent_retry(social):
    c, owner, actor, other, t = social
    url = path(t, "comments")
    r = c.post(
        url, {"body": "  Great sound  ", "timestamp_ms": 1234}, HTTP_IDEMPOTENCY_KEY="comment-one"
    )
    assert r.status_code == 201, r.data
    assert r.data["timestamp"] == 1.234 and r.data["timestamp_ms"] == 1234
    assert r.data["body"] == "Great sound" and r.data["author"] == actor.username
    pk = r.data["id"]
    assert (
        c.post(
            url, {"body": "Great sound", "timestamp_ms": 1234}, HTTP_IDEMPOTENCY_KEY="comment-one"
        ).data["id"]
        == pk
    )
    assert Comment.objects.count() == 1 and Notification.objects.count() == 1
    assert c.post(url, {"body": "Different"}, HTTP_IDEMPOTENCY_KEY="comment-one").status_code == 409
    c.force_authenticate(other)
    assert c.patch(f"/api/v1/comments/{pk}/", {"body": "hijack"}).status_code == 403
    assert c.delete(f"/api/v1/comments/{pk}/").status_code == 403
    c.force_authenticate(actor)
    assert (
        c.patch(f"/api/v1/comments/{pk}/", {"body": "Edited", "timestamp": 2.5}).status_code == 200
    )
    obj = Comment.objects.get(pk=pk)
    assert obj.body == "Edited" and obj.offset_ms == 2500
    assert c.get(f"/api/v1/comments/{pk}/").data["body"] == "Edited"
    assert Notification.objects.count() == 1
    assert c.delete(f"/api/v1/comments/{pk}/").status_code == 204
    assert (
        not Comment.objects.exists()
        and not Notification.objects.exists()
        and not Activity.objects.exists()
    )


@pytest.mark.parametrize(
    "data",
    [
        {"body": ""},
        {"body": "   "},
        {"body": "a" * 2001},
        {"body": "yes", "timestamp": -1},
        {"body": "yes", "timestamp": float("nan")},
        {"body": "yes", "timestamp": 1e308},
        {"body": "yes", "timestamp_ms": 20001},
        {"body": "yes", "timestamp_ms": -1},
        {"body": "yes", "timestamp_ms": 2, "timestamp": 1},
        {"body": "yes", "timestamp_ms": 10**30},
    ],
)
def test_comment_validation(social, data):
    c, _, _, _, t = social
    assert c.post(path(t, "comments"), data).status_code == 400
    assert not Comment.objects.exists()


def test_comment_boundary_and_unknown_duration(social):
    c, _, _, _, t = social
    assert c.post(path(t, "comments"), {"body": "End", "timestamp_ms": 20000}).status_code == 201
    AudioAsset.objects.filter(track=t).update(duration=None)
    assert c.post(path(t, "comments"), {"body": "Unknown", "timestamp_ms": 1}).status_code == 400


def test_notifications_ownership_read_bulk_dismiss_and_visibility(social):
    c, owner, actor, other, t = social
    c.put(path(t, "like"))
    c.put(path(t, "repost"))
    c.post(path(t, "comments"), {"body": "Hello"})
    c.force_authenticate(owner)
    listing = c.get("/api/v1/notifications/")
    assert listing.status_code == 200 and listing.data["count"] == 3
    assert listing["Cache-Control"] == "private, no-store"
    ids = [r["id"] for r in listing.data["results"]]
    assert c.get("/api/v1/notifications/unread-count/").data["count"] == 3
    assert c.post(f"/api/v1/notifications/{ids[0]}/").status_code == 200
    assert c.post(f"/api/v1/notifications/{ids[0]}/").status_code == 200
    assert c.post("/api/v1/notifications/read/", {"ids": ids}, format="json").data["count"] == 2
    assert c.get("/api/v1/notifications/unread-count/").data["count"] == 0
    c.force_authenticate(other)
    assert c.get(f"/api/v1/notifications/{ids[0]}/").status_code == 404
    assert c.post(f"/api/v1/notifications/{ids[0]}/").status_code == 404
    assert c.delete(f"/api/v1/notifications/{ids[0]}/").status_code == 404
    assert c.post("/api/v1/notifications/read/", {"ids": ids}, format="json").status_code == 404
    c.force_authenticate(owner)
    assert c.delete(f"/api/v1/notifications/{ids[0]}/").status_code == 204
    assert c.get("/api/v1/notifications/").data["count"] == 2
    t.visibility = "private"
    t.save()
    assert c.get("/api/v1/notifications/").data["count"] == 0


def test_no_self_notifications_and_private_actor_hidden(social):
    c, owner, actor, _, t = social
    c.force_authenticate(owner)
    c.put(path(t, "like"))
    c.put(path(t, "repost"))
    c.post(path(t, "comments"), {"body": "Mine"})
    assert not Notification.objects.exists()
    c.force_authenticate(actor)
    c.put(path(t, "like"))
    actor.private = True
    actor.save()
    c.force_authenticate(owner)
    assert c.get("/api/v1/notifications/").data["count"] == 0
    assert c.get(f"/api/v1/tracks/{t.pk}/").data["social"]["likes_count"] == 1


def test_followed_publications_feed_and_no_duplicates(social):
    c, owner, actor, _, t = social
    c.put(f"/api/v1/users/{owner.username}/follow/")
    c.force_authenticate(owner)
    t.status = "draft"
    t.save()
    url = f"/api/v1/tracks/{t.pk}/"
    attest_current(c, url)
    assert c.patch(url, {"status": "published"}).status_code == 200
    assert c.patch(url, {"title": "Edit"}).status_code == 200
    p = c.post("/api/v1/playlists/", {"title": "New public playlist", "visibility": "public"})
    assert p.status_code == 201, p.data
    c.force_authenticate(actor)
    r = c.get("/api/v1/feed/")
    assert r.status_code == 200, r.data
    assert {row["kind"] for row in r.data["results"]} == {"publish_track", "publish_playlist"}
    assert r.data["count"] == 2
    t.visibility = "private"
    t.save()
    assert c.get("/api/v1/feed/").data["count"] == 1
    c.delete(f"/api/v1/users/{owner.username}/follow/")
    assert c.get("/api/v1/feed/").data["count"] == 0


def test_cursor_feed_new_events_do_not_repeat(social):
    c, owner, actor, _, t = social
    for i in range(4):
        c.post(path(t, "comments"), {"body": f"Comment{i}"})
    # Deliberately equal timestamps exercise the UUID component of the key.
    Activity.objects.all().update(created_at=timezone.now() - timedelta(minutes=1))
    first = c.get("/api/v1/feed/", {"pagination": "cursor", "page_size": 2})
    assert first.status_code == 200 and first.data["count"] is None
    ids = {r["id"] for r in first.data["results"]}
    c.post(path(t, "comments"), {"body": "New arrives"})
    next_url = first.data["next"]
    parts = urlsplit(next_url)
    second = c.get(parts.path + "?" + parts.query)
    assert second.status_code == 200
    assert ids.isdisjoint({r["id"] for r in second.data["results"]})
    assert len(second.data["results"]) == 2 and second.data["next"] is None
    assert c.get("/api/v1/feed/", {"pagination": "cursor", "cursor": "bad"}).status_code == 400


def test_transaction_rollback_has_no_orphan_events(social):
    c, owner, actor, _, t = social
    with pytest.raises(RuntimeError):
        with transaction.atomic():
            services.track_action(actor, t.pk, "repost")
            raise RuntimeError("rollback")
    assert (
        not Repost.objects.exists()
        and not Activity.objects.exists()
        and not Notification.objects.exists()
    )
    with patch("apps.social.services.notify", side_effect=RuntimeError("notify failed")):
        with pytest.raises(RuntimeError):
            services.track_action(actor, t.pk, "like")
    assert not Like.objects.exists() and not Activity.objects.exists()


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize("action", ["follow", "like", "repost", "comment"])
def test_concurrent_interactions_are_unique(social, action):
    c, owner, actor, _, t = social

    def perform():
        close_old_connections()
        try:
            user = get_user_model().objects.get(pk=actor.pk)
            if action == "follow":
                services.follow(user, owner.username)
            elif action == "comment":
                services.create_comment(
                    user,
                    t.pk,
                    {"body": "Idempotent retry", "timestamp": 1.0, "offset_ms": 1000},
                    "same-key",
                )
            else:
                services.track_action(user, t.pk, action)
        finally:
            close_old_connections()

    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(lambda _: perform(), range(2)))
    model = {"follow": Follow, "like": Like, "repost": Repost, "comment": Comment}[action]
    assert model.objects.count() == 1 and Notification.objects.count() == 1


def test_revoked_session_and_rate_limits(social):
    from django.core.cache import cache

    c, owner, actor, _, t = social
    c.force_authenticate(None)
    token = LoginSerializer.get_token(actor).access_token
    c.credentials(HTTP_AUTHORIZATION="Bearer " + str(token))
    AuthSession.objects.filter(pk=token["sid"]).update(revoked_at=timezone.now())
    assert c.put(path(t, "like")).status_code == 401
    c.credentials()
    c.force_authenticate(actor)
    cache.clear()
    with patch("rest_framework.throttling.ScopedRateThrottle.get_rate", return_value="1/hour"):
        assert c.put(path(t, "like")).status_code == 204
        assert c.put(path(t, "like")).status_code == 429
    cache.clear()


def test_batched_summaries_do_not_scale_queries_per_track(social):
    c, owner, actor, _, t = social
    for i in range(8):
        x = Track.objects.create(
            owner=owner, title=f"Track{i}", visibility="public", status="published"
        )
        AudioAsset.objects.create(
            track=x,
            original_key="f",
            original_bytes=1,
            reserved_bytes=1,
            duration=20,
            codec="mp3",
            sample_rate=44100,
            state="ready",
        )
    with CaptureQueriesContext(connection) as small:
        c.get("/api/v1/tracks/", {"page_size": 1})
    with CaptureQueriesContext(connection) as large:
        c.get("/api/v1/tracks/", {"page_size": 9})
    assert len(large) <= len(small) + 1


@pytest.mark.django_db(transaction=True)
def test_m5_social_upgrade_preserves_relationships_and_metrics():
    from django.db.migrations.executor import MigrationExecutor

    executor = MigrationExecutor(connection)
    latest = executor.loader.graph.leaf_nodes()
    executor.migrate([("social", "0001_initial")])
    executor = MigrationExecutor(connection)
    old = executor.loader.project_state(list(executor.loader.applied_migrations)).apps
    try:
        U = old.get_model("accounts", "User")
        owner = U.objects.create(
            username="m5-social-owner", email="m5socowner@example.com", used_bytes=10
        )
        actor = U.objects.create(username="m5-social-actor", email="m5socactor@example.com")
        t = old.get_model("catalog", "Track").objects.create(
            owner=owner,
            title="Preserved",
            genre="ambient",
            tags=["original"],
            visibility="public",
            status="published",
            published_at=timezone.now(),
        )
        version = old.get_model("audio", "MediaVersion").objects.create(
            track=t,
            original_key="original",
            original_bytes=5,
            reserved_bytes=10,
            playback_key="p.mp3",
            state="ready",
            waveform=[0.1, 0.2],
            sha256="a" * 64,
        )
        asset = old.get_model("audio", "AudioAsset").objects.create(
            track=t,
            active_version=version,
            original_key="original",
            original_bytes=5,
            reserved_bytes=10,
            playback_key="p.mp3",
            state="ready",
            waveform=[0.1, 0.2],
        )
        follow = old.get_model("social", "Follow").objects.create(follower=actor, followee=owner)
        like = old.get_model("social", "Like").objects.create(user=actor, track=t)
        repost = old.get_model("social", "Repost").objects.create(user=actor, track=t)
        comment = old.get_model("social", "Comment").objects.create(
            user=actor, track=t, body="Existing words", timestamp=1.234
        )
        activity = old.get_model("social", "Activity").objects.create(
            actor=actor, track=t, kind="repost"
        )
        credit = old.get_model("discovery", "PlayCredit").objects.create(
            user=actor, track=t, day=timezone.now().date()
        )
        old.get_model("discovery", "TrackDailyStats").objects.create(
            track=t, day=timezone.now().date(), plays=1
        )
        session = old.get_model("accounts", "AuthSession").objects.create(
            user=actor,
            token_version=0,
            refresh_digest="b" * 64,
            expires_at=timezone.now() + timedelta(days=1),
            last_used_at=timezone.now(),
        )
        executor = MigrationExecutor(connection)
        executor.migrate(latest)
        assert Follow.objects.get(pk=follow.pk).followee_id == owner.pk
        assert Like.objects.get(pk=like.pk).track_id == t.pk
        assert Repost.objects.get(pk=repost.pk).track_id == t.pk
        preserved = Comment.objects.get(pk=comment.pk)
        assert (
            preserved.body == "Existing words"
            and preserved.timestamp == 1.234
            and preserved.offset_ms == 1234
        )
        assert Activity.objects.get(pk=activity.pk).kind == "repost"
        assert PlayCredit.objects.get(pk=credit.pk).user_id == actor.pk
        assert TrackDailyStats.objects.get(track_id=t.pk).plays == 1
        assert AuthSession.objects.get(pk=session.pk).refresh_digest == "b" * 64
        assert AudioAsset.objects.get(pk=asset.pk).active_version_id == version.pk
        assert AudioAsset.objects.get(pk=asset.pk).waveform == [0.1, 0.2]
        assert get_user_model().objects.get(pk=owner.pk).used_bytes == 10
        assert not Notification.objects.exists()
    finally:
        MigrationExecutor(connection).migrate(latest)


def test_feed_filters_current_visibility_even_for_actor(social):
    c, owner, actor, _, t = social
    c.put(path(t, "repost"))
    assert c.get("/api/v1/feed/").data["count"] == 1
    t.visibility = "private"
    t.save()
    assert c.get("/api/v1/feed/").data["count"] == 0
    t.visibility = "public"
    t.status = "draft"
    t.save()
    assert c.get("/api/v1/feed/").data["count"] == 0
    t.status = "published"
    t.save()
    AudioAsset.objects.filter(track=t).update(state="failed")
    assert c.get("/api/v1/feed/").data["count"] == 0
    AudioAsset.objects.filter(track=t).update(state="ready")
    actor.is_active = False
    actor.save()
    # Use another valid actor to exercise read-time filtering, not JWT rejection.
    c.force_authenticate(owner)
    assert c.get("/api/v1/users/socialactor/activity/").status_code == 404


def test_publication_rollback_and_anonymous_flags(social):
    c, owner, actor, _, t = social
    c.force_authenticate(owner)
    with patch("apps.social.services.publication", side_effect=RuntimeError("event failed")):
        with pytest.raises(RuntimeError):
            c.post("/api/v1/playlists/", {"title": "Rollback", "visibility": "public"})
    assert not Playlist.objects.filter(title="Rollback").exists()
    c.force_authenticate(None)
    assert c.get(f"/api/v1/tracks/{t.pk}/").data["social"]["liked"] is None
    assert c.get(f"/api/v1/users/{owner.username}/").data["social"]["following"] is None
    assert c.get("/api/v1/notifications/").status_code == 401
