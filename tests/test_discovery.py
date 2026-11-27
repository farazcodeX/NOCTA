from datetime import timedelta
import pytest
from django.contrib.auth import get_user_model
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from rest_framework.test import APIClient
from apps.accounts.serializers import LoginSerializer
from apps.accounts.models import AuthSession
from apps.audio.models import AudioAsset
from apps.catalog.models import Track, Playlist, PlaylistItem
from apps.discovery.models import PlaybackSession, PlayCredit, TrackDailyStats
from apps.discovery import events, queries

pytestmark = pytest.mark.django_db


@pytest.fixture
def catalog(tmp_path, settings):
    settings.MEDIA_ROOT = tmp_path
    (tmp_path / "playback").mkdir()
    (tmp_path / "playback/test.mp3").write_bytes(b"x" * 100)
    User = get_user_model()
    owner = User.objects.create_user(
        username="composer",
        email="owner@example.com",
        verified=True,
        biography="Ambient piano artist",
    )
    listener = User.objects.create_user(username="listener", email="listener@example.com")
    track = Track.objects.create(
        owner=owner,
        title="Moonlight Piano",
        description="gentle nocturnal music",
        genre="ambient",
        tags=["piano", "night"],
        visibility="public",
        status="published",
        published_at=timezone.now(),
    )
    AudioAsset.objects.create(
        track=track,
        original_key="original",
        playback_key="playback/test.mp3",
        original_bytes=1,
        reserved_bytes=1,
        duration=100,
        codec="mp3",
        sample_rate=44100,
        state="ready",
    )
    playlist = Playlist.objects.create(
        owner=owner, title="Evening Collection", description="quiet nights", visibility="public"
    )
    PlaylistItem.objects.create(playlist=playlist, track=track, position=0)
    client = APIClient()
    return client, owner, listener, track, playlist


@pytest.mark.parametrize(
    "q",
    [
        "Moonlight Piano",
        "moon",
        "MOONLIGHT",
        "light",
        "gentle nocturnal",
        "ambient",
        "night",
        "moonlght",
    ],
)
def test_indexed_track_matching(catalog, q):
    c, _, _, t, _ = catalog
    response = c.get("/api/v1/search/", {"q": q, "type": "track"})
    assert response.status_code == 200, response.data
    assert response.data["results"][0]["entity_id"] == str(t.pk)


@pytest.mark.parametrize(
    "kind,q", [("profile", "composer"), ("artist", "composer"), ("playlist", "evening")]
)
def test_entities(catalog, kind, q):
    c, _, _, _, _ = catalog
    r = c.get("/api/v1/search/", {"q": q, "type": kind})
    assert r.status_code == 200, r.data
    assert r.data["count"] == 1
    assert r.data["results"][0]["kind"] == kind


@pytest.mark.parametrize(
    "field,value",
    [("visibility", "private"), ("status", "draft"), ("deleted", True), ("taken_down", True)],
)
def test_public_privacy_including_owner(catalog, field, value):
    c, owner, _, t, _ = catalog
    setattr(t, field, value)
    t.save()
    c.force_authenticate(owner)
    assert c.get("/api/v1/search/", {"q": "moon", "type": "track"}).data["count"] == 0
    assert c.get("/api/v1/discovery/tracks/").data["count"] == 0
    assert c.get("/api/v1/discovery/taxonomy/").data["count"] == 0


@pytest.mark.parametrize("change", ["inactive", "private", "unready"])
def test_account_media_privacy(catalog, change):
    c, owner, _, t, _ = catalog
    if change == "unready":
        AudioAsset.objects.filter(track=t).update(state="failed")
    else:
        setattr(
            owner,
            "is_active" if change == "inactive" else "private",
            False if change == "inactive" else True,
        )
        owner.save()
    assert c.get("/api/v1/search/", {"q": "moon", "type": "track"}).data["count"] == 0


def test_private_playlist_content_is_not_indexed(catalog):
    c, owner, _, _, p = catalog
    secret = Track.objects.create(owner=owner, title="secret pineapple", visibility="private")
    PlaylistItem.objects.create(playlist=p, track=secret, position=1)
    assert c.get("/api/v1/search/", {"q": "pineapple", "type": "playlist"}).data["count"] == 0
    p.visibility = "private"
    p.save()
    assert c.get("/api/v1/search/", {"q": "evening", "type": "playlist"}).data["count"] == 0


@pytest.mark.parametrize("q", ["a", "x" * 201, " ".join(["word"] * 13), "abc\x00def", "㍿" * 60])
def test_invalid_queries(catalog, q):
    assert catalog[0].get("/api/v1/search/", {"q": q}).status_code == 400


def test_empty_unicode_filters_ranking_and_pages(catalog):
    c, owner, _, t, _ = catalog
    assert c.get("/api/v1/search/").data["count"] == 0
    t.title = "آرامش شب"
    t.save()
    assert c.get("/api/v1/search/", {"q": "آرامش", "type": "track"}).data["count"] == 1
    t.title = "Moonlight Piano"
    t.save()
    assert (
        c.get("/api/v1/search/", {"q": "moon", "type": "track", "genre": "jazz"}).data["count"] == 0
    )
    assert (
        c.get("/api/v1/search/", {"q": "moon", "type": "track", "duration_min": 101}).data["count"]
        == 0
    )
    assert (
        c.get("/api/v1/search/", {"q": "moon", "type": "track", "artist": "invalid"}).status_code
        == 400
    )
    t.artists.add(owner)
    assert c.get("/api/v1/search/", {"q": "composer", "type": "track"}).data["count"] == 1
    first = c.get("/api/v1/search/", {"q": "moon", "page_size": 1}).data
    assert first == c.get("/api/v1/search/", {"q": "moon", "page_size": 1}).data
    assert c.get("/api/v1/search/", {"q": "moon", "page": 999}).status_code == 404


@pytest.mark.parametrize("kind,name", [("genre", "ambient"), ("tag", "night")])
def test_taxonomy(catalog, kind, name):
    c = catalog[0]
    r = c.get("/api/v1/discovery/taxonomy/", {"kind": kind, "name": name})
    assert r.status_code == 200, r.data
    assert r.data["results"] == [{"name": name, "tracks": 1}]
    assert (
        c.get("/api/v1/discovery/taxonomy/", {"kind": kind, "q": "%' OR TRUE --"}).data["count"]
        == 0
    )


def test_recent_and_metrics_window(catalog):
    c, owner, _, t, _ = catalog
    other = Track.objects.create(
        owner=owner,
        title="other",
        visibility="public",
        status="published",
        published_at=timezone.now() - timedelta(days=5),
    )
    AudioAsset.objects.create(
        track=other,
        original_key="o",
        original_bytes=1,
        reserved_bytes=1,
        duration=100,
        codec="mp3",
        sample_rate=44100,
        state="ready",
    )
    today = timezone.now().date()
    TrackDailyStats.objects.create(track=other, day=today - timedelta(days=7), plays=50)
    TrackDailyStats.objects.create(track=t, day=today - timedelta(days=6), plays=1)
    assert c.get("/api/v1/discovery/tracks/").data["results"][0]["id"] == str(t.pk)
    assert c.get("/api/v1/discovery/tracks/", {"mode": "trending"}).data["results"][0]["id"] == str(
        t.pk
    )
    assert c.get("/api/v1/discovery/tracks/", {"mode": "popular"}).data["results"][0]["id"] == str(
        other.pk
    )
    assert c.get("/api/v1/discovery/tracks/", {"mode": "oldest"}).data["results"][0]["id"] == str(
        other.pk
    )


def test_related_deterministic_and_private_seed(catalog):
    c, owner, _, t, _ = catalog
    peer = Track.objects.create(
        owner=owner, title="peer", genre="ambient", visibility="public", status="published"
    )
    AudioAsset.objects.create(
        track=peer,
        original_key="o",
        original_bytes=1,
        reserved_bytes=1,
        duration=100,
        codec="mp3",
        sample_rate=44100,
        state="ready",
    )
    url = "/api/v1/discovery/tracks/"
    assert c.get(url, {"mode": "related", "track": t.pk}).data["results"][0]["id"] == str(peer.pk)
    peer.visibility = "private"
    peer.save()
    assert c.get(url, {"mode": "related", "track": t.pk}).data["count"] == 0
    assert c.get(url, {"mode": "related", "track": peer.pk}).status_code == 404
    assert c.get(url, {"mode": "related", "track": "bad"}).status_code == 400


def jwt(c, user):
    token = LoginSerializer.get_token(user).access_token
    c.credentials(HTTP_AUTHORIZATION="Bearer " + str(token))
    return token


def attempt(catalog):
    c, _, listener, t, _ = catalog
    token = jwt(c, listener)
    r = c.post(f"/api/v1/tracks/{t.pk}/playback-sessions/")
    assert r.status_code == 201, r.data
    return c, token, PlaybackSession.objects.get(pk=r.data["id"])


def test_real_stream_handoff_elapsed_credit_and_idempotency(catalog):
    c, token, s = attempt(catalog)
    url = f"/api/v1/playback-sessions/{s.pk}/complete/"
    assert c.post(url, {"seconds": 30}).status_code == 400
    assert (
        c.get(f"/api/v1/tracks/{s.track_id}/stream/", {"playback_session": str(s.pk)}).status_code
        == 200
    )
    assert c.post(url, {"seconds": 30}).status_code == 400
    PlaybackSession.objects.filter(pk=s.pk).update(
        delivered_at=timezone.now() - timedelta(seconds=31)
    )
    assert c.post(url, {"seconds": 30}).data == {"credited": True}
    assert c.post(url, {"seconds": 30}).data == {"credited": False}
    assert TrackDailyStats.objects.get().plays == 1
    s2 = events.start(s.user, token, s.track_id)
    PlaybackSession.objects.filter(pk=s2.pk).update(
        delivered_at=timezone.now() - timedelta(seconds=31)
    )
    assert not events.complete(s.user, token, s2.pk, 30)
    assert PlayCredit.objects.count() == 1


@pytest.mark.parametrize("reason", ["expired", "revoked", "wrong_user", "too_long", "no_handoff"])
def test_invalid_playback(catalog, reason):
    c, token, s = attempt(catalog)
    PlaybackSession.objects.filter(pk=s.pk).update(
        delivered_at=timezone.now() - timedelta(seconds=31)
    )
    if reason == "expired":
        PlaybackSession.objects.filter(pk=s.pk).update(
            expires_at=timezone.now() - timedelta(seconds=1)
        )
    if reason == "revoked":
        AuthSession.objects.filter(pk=s.auth_session_id).update(revoked_at=timezone.now())
    if reason == "wrong_user":
        jwt(c, catalog[1])
    if reason == "no_handoff":
        PlaybackSession.objects.filter(pk=s.pk).update(delivered_at=None)
    response = c.post(
        f"/api/v1/playback-sessions/{s.pk}/complete/",
        {"seconds": 1010 if reason == "too_long" else 30},
    )
    assert response.status_code in {400, 401, 404}, response.data
    assert PlayCredit.objects.count() == 0


def test_hard_start_budget(catalog, settings):
    settings.NOCTA_PLAYBACK_START_LIMIT = 1
    c, _, _ = attempt(catalog)
    assert c.post(f"/api/v1/tracks/{catalog[3].pk}/playback-sessions/").status_code == 400


def test_indexes_and_bounded_query_count(catalog):
    c, owner, _, t, _ = catalog
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT indexname FROM pg_indexes WHERE indexname LIKE '%fts_gin' OR indexname LIKE '%heading_trgm'"
        )
        assert len(cursor.fetchall()) == 6
    with CaptureQueriesContext(connection) as captured:
        response = c.get("/api/v1/search/", {"q": "moon"})
    assert response.status_code == 200, response.data
    assert len(captured) <= 5
    assert "to_tsvector" in str(queries.search("moon", "track").query)


@pytest.mark.django_db(transaction=True)
def test_concurrent_completion_counts_once(catalog):
    from concurrent.futures import ThreadPoolExecutor
    from django.db import close_old_connections

    c, token, s = attempt(catalog)
    PlaybackSession.objects.filter(pk=s.pk).update(
        delivered_at=timezone.now() - timedelta(seconds=31)
    )

    def finish():
        close_old_connections()
        try:
            user = get_user_model().objects.get(pk=s.user_id)
            return events.complete(user, token, s.pk, 30)
        finally:
            close_old_connections()

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: finish(), range(2)))
    assert sorted(results) == [False, True]
    assert PlayCredit.objects.count() == 1
    assert TrackDailyStats.objects.get().plays == 1


def test_rate_limiting_and_cache_privacy(catalog):
    from unittest.mock import patch
    from django.core.cache import cache

    cache.clear()
    c = catalog[0]
    with patch("rest_framework.throttling.ScopedRateThrottle.get_rate", return_value="1/hour"):
        r = c.get("/api/v1/search/", {"q": "moon"})
        assert r.status_code == 200
        assert r["Cache-Control"] == "private, no-store"
        assert c.get("/api/v1/search/", {"q": "moon"}).status_code == 429
    cache.clear()


def test_retention_dry_run_and_counter_consistency(catalog):
    from django.core.management import call_command
    from io import StringIO

    c, token, s = attempt(catalog)
    day = timezone.now().date() - timedelta(days=91)
    PlayCredit.objects.create(user=s.user, track=s.track, day=day)
    TrackDailyStats.objects.create(track=s.track, day=day, plays=1)
    PlaybackSession.objects.filter(pk=s.pk).update(expires_at=timezone.now() - timedelta(days=1))
    call_command("cleanup_discovery", dry_run=True, stdout=StringIO())
    assert PlayCredit.objects.count() == 1
    call_command("cleanup_discovery", stdout=StringIO())
    assert PlayCredit.objects.count() == 0 and TrackDailyStats.objects.count() == 0
    assert not PlaybackSession.objects.exists()


def test_search_sort_modes_and_publication(catalog):
    c, owner, _, t, p = catalog
    for order in ["relevance", "recent", "oldest", "popular", "trending"]:
        r = c.get("/api/v1/search/", {"q": "moon", "type": "track", "ordering": order})
        assert r.status_code == 200, r.data
        assert r.data["count"] == 1
    assert c.get("/api/v1/search/", {"q": "moon", "ordering": "popular"}).status_code == 400
    assert c.get("/api/v1/search/", {"q": "moon", "ordering": "email"}).status_code == 400
    c.force_authenticate(owner)
    r = c.post("/api/v1/playlists/", {"title": "Public new playlist", "visibility": "public"})
    assert r.status_code == 201, r.data
    created = Playlist.objects.get(pk=r.data["id"])
    assert created.published_at is not None
    before = created.published_at
    assert c.patch(f"/api/v1/playlists/{created.pk}/", {"title": "Updated"}).status_code == 200
    created.refresh_from_db()
    assert created.published_at == before


def test_read_time_credit_privacy_and_live_metadata_update(catalog):
    c, owner, _, t, p = catalog
    credit = get_user_model().objects.create_user(
        username="secretperformer", email="secret@example.com", private=True
    )
    t.artists.add(credit)
    assert c.get("/api/v1/search/", {"q": "moon"}).data["results"][0]["byline"] == owner.username
    assert c.get("/api/v1/search/", {"q": "secretperformer", "type": "track"}).data["count"] == 0
    credit.private = False
    credit.save()
    assert c.get("/api/v1/search/", {"q": "secretperformer", "type": "track"}).data["count"] == 1
    assert c.get("/api/v1/search/", {"q": "moon"}).data["results"][0]["byline"] == credit.username
    t.title = "Brand New Symphony"
    t.save()
    assert c.get("/api/v1/search/", {"q": "brand new", "type": "track"}).data["count"] == 1


def test_invalid_ticket_and_cross_track_handoff(catalog):
    c, token, s = attempt(catalog)
    path = f"/api/v1/tracks/{s.track_id}/stream/"
    assert c.get(path, {"ticket": "invalid", "playback_session": s.pk}).status_code == 401
    assert c.get(path, {"playback_session": "bad"}).status_code == 400
    other = Track.objects.create(
        owner=catalog[1], title="another", status="published", visibility="public"
    )
    AudioAsset.objects.create(
        track=other,
        original_key="o",
        playback_key="playback/test.mp3",
        original_bytes=1,
        reserved_bytes=1,
        duration=100,
        codec="mp3",
        sample_rate=44100,
        state="ready",
    )
    assert (
        c.get(f"/api/v1/tracks/{other.pk}/stream/", {"playback_session": s.pk}).status_code == 404
    )
    assert PlayCredit.objects.count() == 0


@pytest.mark.django_db(transaction=True)
def test_m4_upgrade_preserves_active_version_and_session():
    from django.db.migrations.executor import MigrationExecutor

    executor = MigrationExecutor(connection)
    latest = executor.loader.graph.leaf_nodes()
    executor.migrate([("discovery", None), ("catalog", "0003_track_published_at_and_more")])
    executor = MigrationExecutor(connection)
    old = executor.loader.project_state(list(executor.loader.applied_migrations)).apps
    try:
        user = old.get_model("accounts", "User").objects.create(
            username="m4-upgrade", email="m4@example.com", used_bytes=321
        )
        track = old.get_model("catalog", "Track").objects.create(
            owner=user,
            title="Unchanged music",
            tags=["original"],
            genre="ambient",
            status="published",
            visibility="public",
            published_at=timezone.now(),
        )
        version = old.get_model("audio", "MediaVersion").objects.create(
            track=track,
            original_key="original",
            original_bytes=100,
            reserved_bytes=321,
            playback_key="ready.mp3",
            state="ready",
            duration=100,
            waveform=[0.1, 0.7],
            sha256="a" * 64,
            profile="mp3-v1-encoded",
        )
        asset = old.get_model("audio", "AudioAsset").objects.create(
            track=track,
            active_version=version,
            original_key="original",
            original_bytes=100,
            reserved_bytes=321,
            playback_key="ready.mp3",
            state="ready",
            duration=100,
            waveform=[0.1, 0.7],
        )
        session = old.get_model("accounts", "AuthSession").objects.create(
            user=user,
            token_version=0,
            refresh_digest="b" * 64,
            expires_at=timezone.now() + timedelta(days=1),
            last_used_at=timezone.now(),
        )
        playlist = old.get_model("catalog", "Playlist").objects.create(
            owner=user, title="Preserved playlist", revision=4, visibility="public"
        )
        old.get_model("catalog", "PlaylistItem").objects.create(
            playlist=playlist, track=track, position=0
        )
        executor = MigrationExecutor(connection)
        executor.migrate(latest)
        from apps.audio.models import MediaVersion

        active = AudioAsset.objects.get(pk=asset.pk)
        assert active.active_version_id == version.pk and active.waveform == [0.1, 0.7]
        assert MediaVersion.objects.get(pk=version.pk).sha256 == "a" * 64
        assert get_user_model().objects.get(pk=user.pk).used_bytes == 321
        assert AuthSession.objects.get(pk=session.pk).refresh_digest == "b" * 64
        preserved = Playlist.objects.get(pk=playlist.pk)
        assert preserved.revision == 4 and preserved.published_at is None
        assert preserved.items.get().track_id == track.pk
        assert not PlaybackSession.objects.exists()
    finally:
        MigrationExecutor(connection).migrate(latest)


def test_recommendations_personalized_visibility_order_and_pagination(catalog):
    from apps.social.models import Follow, Like

    client, owner, listener, seed, _ = catalog
    users = get_user_model()
    followed = users.objects.create_user(username="followed", email="followed@example.com")
    outsider = users.objects.create_user(username="outsider", email="outsider@example.com")
    private_artist = users.objects.create_user(
        username="private_artist", email="private@example.com", private=True
    )

    def candidate(creator, title, **changes):
        values = {
            "visibility": "public",
            "status": "published",
            "published_at": seed.published_at,
        }
        track = Track.objects.create(owner=creator, title=title, **(values | changes))
        AudioAsset.objects.create(
            track=track,
            original_key="original",
            original_bytes=1,
            reserved_bytes=1,
            state="ready",
        )
        return track

    url = "/api/v1/discovery/recommendations/"
    assert client.get(url).status_code == 401
    client.force_authenticate(listener)
    assert client.get(url).data["results"] == []
    liked_peer = candidate(owner, "Liked creator")
    credited = candidate(outsider, "Public collaboration")
    credited.artists.add(followed, private_artist)
    release = candidate(followed, "Followed release")
    candidate(followed, "Private", visibility="private")
    candidate(followed, "Draft", status="draft")
    candidate(followed, "Taken down", taken_down=True)
    candidate(listener, "Own track").artists.add(followed)
    unavailable = candidate(followed, "Unavailable")
    unavailable.audio.delete()
    private_credit = candidate(outsider, "Private credit only")
    private_credit.artists.add(private_artist)
    Follow.objects.create(follower=listener, followee=followed)
    Follow.objects.create(follower=listener, followee=private_artist)
    Like.objects.create(user=listener, track=seed)

    with CaptureQueriesContext(connection) as sql:
        page = client.get(url, {"page_size": 2})
    assert page.status_code == 200
    assert page["Cache-Control"] == "private, no-store"
    assert len(sql) <= 3
    assert page.data["count"] == 3 and page.data["next"]
    assert [row["id"] for row in page.data["results"]] == [
        str(pk) for pk in sorted([release.pk, credited.pk])
    ]
    assert {row["recommendation_reason"] for row in page.data["results"]} == {"followed_artist"}
    assert private_artist.username not in str(page.data)
    second = client.get(url, {"page_size": 2, "page": 2}).data
    assert [(row["id"], row["recommendation_reason"]) for row in second["results"]] == [
        (str(liked_peer.pk), "liked_creator")
    ]
    assert client.get(url, {"page_size": 2}).data == page.data
    client.force_authenticate(outsider)
    assert client.get(url, {"user": str(listener.pk)}).data["results"] == []
    client.force_authenticate(listener)
    Follow.objects.filter(follower=listener, followee=followed).delete()
    assert [row["id"] for row in client.get(url).data["results"]] == [str(liked_peer.pk)]
    seed.visibility = "private"
    seed.save(update_fields=["visibility"])
    assert client.get(url).data["results"] == []


def test_artist_highlights_rank_qualified_tracks_and_public_co_credits(catalog):
    client, owner, listener, seed, _ = catalog
    users = get_user_model()
    collaborator = users.objects.create_user(username="duet", email="duet@example.com")
    private = users.objects.create_user(
        username="private_duet", email="private@example.com", private=True
    )
    seed.artists.add(owner, collaborator, private)
    newest = Track.objects.create(
        owner=listener,
        title="Credited release",
        visibility="public",
        status="published",
        published_at=seed.published_at + timedelta(seconds=1),
    )
    newest.artists.add(owner, collaborator)
    AudioAsset.objects.create(
        track=newest, original_key="original", original_bytes=1, reserved_bytes=1, state="ready"
    )
    draft = Track.objects.create(owner=owner, title="Unreleased")
    draft.artists.add(owner, listener)
    url = f"/api/v1/users/{owner.username}/artist-highlights/"
    result = client.get(url).data
    assert result["latest"]["id"] == str(newest.pk)
    assert result["track_order"] == "recent"
    assert [track["id"] for track in result["tracks"]] == [str(newest.pk), str(seed.pk)]
    assert [artist["username"] for artist in result["related_artists"]] == ["duet"]
    assert "private_duet" not in str(result)
    TrackDailyStats.objects.create(track=seed, day=timezone.localdate(), plays=2)
    with CaptureQueriesContext(connection) as sql:
        response = client.get(url)
    assert response.status_code == 200
    assert len(sql) <= 6
    assert response.data["track_order"] == "popular"
    assert [track["id"] for track in response.data["tracks"]] == [str(seed.pk)]
    assert "score" not in response.data["tracks"][0]
    assert response["Cache-Control"] == "private, no-store"
    owner.private = True
    owner.save(update_fields=["private"])
    client.force_authenticate(owner)
    assert client.get(url).status_code == 404
    empty = client.get("/api/v1/users/unused/artist-highlights/")
    assert empty.status_code == 404


HISTORY = "/api/v1/me/recently-played/"


def history_ticket(client, track):
    response = client.post(f"/api/v1/tracks/{track.pk}/playback-ticket/", {"recently_played": True})
    assert response.status_code == 200, response.data
    return response.data


def history_finish(client, ticket, seconds=None):
    return client.post(
        f"/api/v1/playback-sessions/{ticket['history_session']}/recently-played/",
        {"seconds": ticket["history_threshold"] if seconds is None else seconds},
    )


def history_deliver(client, ticket, age=6):
    response = client.get(ticket["url"], HTTP_RANGE="bytes=0-9")
    assert response.status_code == 206
    assert b"".join(response.streaming_content)
    assert PlaybackSession.objects.filter(
        pk=ticket["history_session"], delivered_at__isnull=False
    ).update(delivered_at=timezone.now() - timedelta(seconds=age))


def test_history_requires_delivery_progress_and_same_session(catalog):
    from apps.discovery.models import RecentlyPlayed

    c, owner, listener, track, _ = catalog
    assert c.get(HISTORY).status_code == 401
    assert c.delete(HISTORY).status_code == 401
    assert c.get(f"/api/v1/tracks/{track.pk}/stream/").status_code == 200
    jwt(c, listener)
    ticket = history_ticket(c, track)
    assert history_finish(c, ticket).status_code == 400
    assert c.head(ticket["url"]).status_code == 200
    assert c.get(ticket["url"], HTTP_RANGE="bytes=999-").status_code == 416
    assert history_finish(c, ticket).status_code == 400
    from urllib.parse import parse_qs, urlsplit

    renewed = c.post(
        f"/api/v1/tracks/{track.pk}/playback-ticket/",
        {"ticket": parse_qs(urlsplit(ticket["url"]).query)["ticket"]},
    )
    assert renewed.status_code == 200
    assert "history_session" not in renewed.data
    assert PlaybackSession.objects.filter(for_history=True).count() == 1
    ticket["url"] = renewed.data["url"]
    history_deliver(c, ticket, age=1)
    assert history_finish(c, ticket).status_code == 400
    history_deliver(c, ticket)
    assert history_finish(c, ticket, 4).status_code == 400
    stranger = APIClient()
    jwt(stranger, owner)
    assert history_finish(stranger, ticket).status_code == 404
    jwt(stranger, listener)
    assert history_finish(stranger, ticket).status_code == 404
    assert history_finish(c, ticket).status_code == 204
    entry = RecentlyPlayed.objects.get()
    assert history_finish(c, ticket).status_code == 204
    entry.refresh_from_db()
    response = c.get(HISTORY)
    assert response["Cache-Control"] == "private, no-store"
    assert response.data["results"][0]["track"]["id"] == str(track.pk)
    assert set(response.data["results"][0]) == {"track", "last_played_at"}
    assert not PlayCredit.objects.exists()
    assert not TrackDailyStats.objects.exists()
    assert (
        c.post(
            f"/api/v1/playback-sessions/{ticket['history_session']}/complete/", {"seconds": 30}
        ).status_code
        == 404
    )


def test_history_replay_order_retention_and_isolation(catalog, monkeypatch):
    from apps.discovery.models import RecentlyPlayed
    from apps.discovery import history
    from django.db import IntegrityError, transaction

    c, owner, listener, first, _ = catalog
    second = Track.objects.create(
        owner=owner, title="Other", visibility="public", status="published"
    )
    AudioAsset.objects.filter(track=first).update(duration=4)
    AudioAsset.objects.create(
        track=second,
        original_key="other",
        playback_key="playback/test.mp3",
        original_bytes=1,
        reserved_bytes=1,
        duration=100,
        codec="mp3",
        sample_rate=44100,
        state="ready",
    )
    jwt(c, listener)
    for track in (first, second, first):
        ticket = history_ticket(c, track)
        history_deliver(c, ticket)
        if track == first:
            assert ticket["history_threshold"] == 2
        assert history_finish(c, ticket).status_code == 204
    assert RecentlyPlayed.objects.count() == 2
    with pytest.raises(IntegrityError), transaction.atomic():
        RecentlyPlayed.objects.create(user=listener, track=first, last_played_at=timezone.now())
    page = c.get(HISTORY, {"page_size": 1})
    assert page.data["count"] == 2
    assert page.data["next"]
    assert page.data["results"][0]["track"]["id"] == str(first.pk)
    RecentlyPlayed.objects.update(last_played_at=timezone.now())
    response = c.get(HISTORY)
    assert [item["track"]["id"] for item in response.data["results"]] == sorted(
        [str(first.pk), str(second.pk)]
    )
    monkeypatch.setattr(history, "HISTORY_LIMIT", 1)
    final = history_ticket(c, first)
    history_deliver(c, final)
    assert history_finish(c, final).status_code == 204
    assert RecentlyPlayed.objects.get().track_id == first.pk
    other = APIClient()
    jwt(other, owner)
    assert other.get(HISTORY).data["count"] == 0
    assert other.delete(f"{HISTORY}{first.pk}/").status_code == 204
    assert other.delete(HISTORY).status_code == 204
    assert c.get(HISTORY).data["count"] == 1
    pending = history_ticket(c, first)
    history_deliver(c, pending)
    assert c.delete(f"{HISTORY}{first.pk}/").status_code == 204
    assert history_finish(c, pending).status_code == 404
    assert c.get(HISTORY).data["count"] == 0
    for client in (c, other):
        ticket = history_ticket(client, second)
        history_deliver(client, ticket)
        assert history_finish(client, ticket).status_code == 204
    pending = history_ticket(c, first)
    history_deliver(c, pending)
    assert c.delete(HISTORY).status_code == 204
    assert history_finish(c, pending).status_code == 404
    assert other.get(HISTORY).data["count"] == 1


@pytest.mark.parametrize("change", ["private", "unready", "expired"])
def test_history_checks_current_eligibility_and_expiry(catalog, change):
    c, _, listener, track, _ = catalog
    jwt(c, listener)
    first = history_ticket(c, track)
    history_deliver(c, first)
    assert history_finish(c, first).status_code == 204
    pending = history_ticket(c, track)
    history_deliver(c, pending)
    if change == "private":
        Track.objects.filter(pk=track.pk).update(visibility="private")
    elif change == "unready":
        AudioAsset.objects.filter(track=track).update(state="failed")
    else:
        PlaybackSession.objects.filter(pk=pending["history_session"]).update(
            expires_at=timezone.now() - timedelta(seconds=1)
        )
    assert history_finish(c, pending).status_code == 404
    assert c.get(HISTORY).data["count"] == (1 if change == "expired" else 0)
