"""M3 catalog metadata tests: real PostgreSQL, no audio bytes or pipeline mocks."""

import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import pytest
from django.contrib import admin
from django.contrib.auth import get_user_model
from django.db import IntegrityError, close_old_connections, connection, transaction
from django.test import RequestFactory
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from rest_framework.test import APIClient

from apps.catalog.models import Playlist, PlaylistItem, Track
from tests.test_catalog import ready_asset

pytestmark = pytest.mark.django_db
User = get_user_model()
BASE = "/api/v1/"


@pytest.fixture
def owner():
    return User.objects.create_user(
        username="catalogowner", email="owner@example.com", verified=True
    )


@pytest.fixture
def other():
    return User.objects.create_user(
        username="catalogother", email="other@example.com", verified=True
    )


def client(user=None):
    result = APIClient()
    if user:
        result.force_authenticate(user)
    return result


def track(owner, *, ready=False, **kwargs):
    defaults = {
        "title": "Recording",
        "status": "published" if ready else "draft",
        "visibility": "public" if ready else "private",
    }
    defaults.update(kwargs)
    result = Track.objects.create(owner=owner, **defaults)
    if ready:
        ready_asset(result)
    return result


def playlist(owner, **kwargs):
    return Playlist.objects.create(owner=owner, title="Collection", **kwargs)


def items_url(p):
    return BASE + f"playlists/{p.pk}/items/"


def replace(c, p, revision, tracks):
    return c.put(
        items_url(p), {"revision": revision, "tracks": [str(t.pk) for t in tracks]}, format="json"
    )


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"title": ""},
        {"title": "   "},
        {"title": "x" * 201},
        {"title": "Title", "description": "x" * 10001},
        {"title": "Title", "genre": "x" * 81},
        {"title": "Title", "status": "processing"},
        {"title": "Title", "visibility": "unlisted"},
        {"title": "Title", "tags": [" "]},
        {"title": "Title", "tags": ["x" * 41]},
        {"title": "Title", "tags": [str(i) for i in range(21)]},
        {"title": "Title", "tags": [True]},
        {"title": "Title", "tags": "music"},
        {"title": "Title", "artists": [str(uuid.uuid4())]},
    ],
)
def test_track_metadata_validation(owner, payload):
    response = client(owner).post(BASE + "tracks/", payload, format="json")
    assert response.status_code == 400 and "error" in response.data
    assert not Track.objects.exists()


def test_track_defaults_normalization_and_protected_fields(owner, other):
    response = client(owner).post(
        BASE + "tracks/",
        {
            "title": "  Recording  ",
            "genre": "  Ambient  ",
            "tags": [" Night ", "night", "FIELD"],
            "owner": str(other.pk),
            "taken_down": True,
            "deleted": True,
            "duration": 999,
            "audio_state": "ready",
            "published_at": "2020-01-01T00:00:00Z",
        },
        format="json",
    )
    assert response.status_code == 201
    assert response["Cache-Control"] == "private, no-store"
    obj = Track.objects.get(pk=response.data["id"])
    assert obj.owner == owner and obj.title == "Recording" and obj.genre == "ambient"
    assert obj.tags == ["field", "night"] and not obj.deleted and not obj.taken_down
    assert obj.status == "draft" and obj.visibility == "private" and obj.published_at is None
    assert response.data["duration"] is None and response.data["audio_state"] is None
    assert not hasattr(obj, "audio")


@pytest.mark.parametrize("state", [None, "queued", "processing", "failed"])
def test_publication_requires_existing_ready_media_metadata(owner, state):
    obj = track(owner)
    if state:
        asset = ready_asset(obj)
        asset.state = state
        asset.save(update_fields=["state"])
    response = client(owner).post(BASE + f"tracks/{obj.pk}/publication/", {"status": "published"})
    assert response.status_code == 400 and "ready audio" in str(response.data)
    obj.refresh_from_db()
    assert obj.status == "draft" and obj.published_at is None
    assert client().get(BASE + f"tracks/{obj.pk}/").status_code == 404


def test_creation_cannot_publish_or_forge_media(owner):
    response = client(owner).post(
        BASE + "tracks/",
        {
            "title": "No media",
            "visibility": "public",
            "status": "published",
            "audio_state": "ready",
        },
    )
    assert response.status_code == 400 and not Track.objects.exists()


def test_publish_unpublish_and_first_publication_timestamp(owner):
    obj = track(owner)
    ready_asset(obj)
    c = client(owner)
    url = BASE + f"tracks/{obj.pk}/"
    assert c.patch(url, {"status": "published", "visibility": "public"}).status_code == 200
    obj.refresh_from_db()
    first = obj.published_at
    assert first is not None and client().get(url).status_code == 200
    assert c.post(url + "publication/", {"status": "draft"}).status_code == 200
    assert client().get(url).status_code == 404
    assert c.post(url + "publication/", {"status": "published"}).status_code == 200
    assert c.patch(url, {"description": "edited"}).status_code == 200
    obj.refresh_from_db()
    assert obj.published_at == first


def test_ready_is_not_published_and_legacy_unready_publication_is_hidden(owner):
    draft = track(owner, ready=True, status="draft")
    legacy = track(owner, status="published", visibility="public")
    public = client().get(BASE + "tracks/")
    assert public.data["count"] == 0
    own = client(owner).get(BASE + "me/tracks/")
    assert own.data["count"] == 2
    for obj in (draft, legacy):
        assert client().get(BASE + f"tracks/{obj.pk}/").status_code == 404


def test_track_ownership_and_credit_is_not_edit_authority(owner, other):
    obj = track(owner, ready=True)
    obj.artists.add(other)
    c = client(other)
    url = BASE + f"tracks/{obj.pk}/"
    assert c.get(url).status_code == 200
    for method, payload in [
        ("patch", {"title": "stolen"}),
        ("put", {"title": "stolen"}),
        ("post", {"status": "draft"}),
    ]:
        target = url + "publication/" if method == "post" else url
        assert getattr(c, method)(target, payload).status_code == 403
    assert c.delete(url).status_code == 403
    assert client().post(BASE + "tracks/", {"title": "no auth"}).status_code == 401
    obj.visibility = "private"
    obj.save()
    assert c.get(url).status_code == 404
    assert client().get(BASE + f"tracks/{uuid.uuid4()}/").status_code == 404


def test_artist_constraints_and_private_profile_credit_privacy(owner, other):
    c = client(owner)
    other.private = True
    other.save()
    assert (
        c.post(
            BASE + "tracks/", {"title": "private credit", "artists": [str(other.pk)]}, format="json"
        ).status_code
        == 400
    )
    other.private = False
    other.save()
    assert (
        c.post(
            BASE + "tracks/",
            {"title": "duplicates", "artists": [str(other.pk), str(other.pk)]},
            format="json",
        ).status_code
        == 400
    )
    response = c.post(
        BASE + "tracks/", {"title": "credit", "artists": [str(other.pk)]}, format="json"
    )
    assert response.status_code == 201 and response.data["artists"] == [str(other.pk)]
    obj = Track.objects.get(pk=response.data["id"])
    ready_asset(obj)
    assert (
        c.patch(
            BASE + f"tracks/{obj.pk}/", {"status": "published", "visibility": "public"}
        ).status_code
        == 200
    )
    other.private = True
    other.save()
    assert client().get(BASE + f"tracks/{obj.pk}/").data["artists"] == []
    assert client().get(BASE + f"tracks/?artists={other.pk}").data["count"] == 0


def test_library_owner_intersection_filters_and_privacy(owner, other):
    a, b = track(owner), track(owner, ready=True, genre="ambient", tags=["night"])
    foreign = track(other)
    c = client(owner)
    assert c.get(BASE + "me/tracks/").data["count"] == 2
    assert c.get(BASE + "me/tracks/?status=draft&visibility=private").data["results"][0][
        "id"
    ] == str(a.pk)
    assert c.get(BASE + "me/tracks/?genre=AMBIENT&tag=Night").data["results"][0]["id"] == str(b.pk)
    assert c.get(BASE + f"me/tracks/?owner={other.pk}").data["count"] == 0
    assert client().get(BASE + "me/tracks/").status_code == 401
    assert client(other).get(BASE + f"tracks/{a.pk}/").status_code == 404
    assert c.get(BASE + f"tracks/{foreign.pk}/").status_code == 404
    assert c.get(BASE + "me/tracks/?owner=bad-id").status_code == 400
    assert c.get(BASE + "me/tracks/?status=processing").status_code == 400


def test_owned_tracks_created_at_ordering_breaks_ties_across_pages(owner, other):
    timestamp = timezone.now()
    tied = [
        track(owner, id=uuid.UUID(int=number), title=f"Tied session {number}", genre="ambient")
        for number in range(14, 0, -1)
    ]
    Track.objects.filter(pk__in=[row.pk for row in tied]).update(created_at=timestamp)
    older = track(owner, title="Tied session older", genre="ambient")
    newer = track(owner, title="Tied session newer", genre="ambient")
    Track.objects.filter(pk=older.pk).update(created_at=timestamp - timedelta(days=1))
    Track.objects.filter(pk=newer.pk).update(created_at=timestamp + timedelta(days=1))
    track(owner, title="Unrelated title", genre="ambient")
    track(owner, title="Tied session different genre", genre="rock")
    public_older = track(owner, ready=True, title="Tied session published", genre="ambient")
    public_newer = track(owner, ready=True, title="Another public session", genre="ambient")
    Track.objects.filter(pk=public_older.pk).update(created_at=timestamp - timedelta(days=1))
    Track.objects.filter(pk=public_newer.pk).update(created_at=timestamp + timedelta(days=1))
    foreign = track(other, title="Tied session other owner", genre="ambient")

    c = client(owner)
    tied_ids = sorted(str(row.pk) for row in tied)
    query = {"search": "Tied session", "genre": "AMBIENT", "status": "draft", "page_size": 12}
    for ordering, first, last in (
        (None, newer, older),
        ("-created_at", newer, older),
        ("created_at", older, newer),
    ):
        params = {**query, "ordering": ordering} if ordering else query
        first_response = c.get(BASE + "me/tracks/", params)
        assert first_response.status_code == 200
        first_page = first_response.data
        assert set(first_page) == {"count", "next", "previous", "results"}
        assert first_page["count"] == 16
        assert first_page["previous"] is None
        assert first_page["next"]
        assert len(first_page["results"]) == 12
        second_response = c.get(first_page["next"])
        assert second_response.status_code == 200
        second_page = second_response.data
        assert second_page["count"] == 16
        assert second_page["previous"] and second_page["next"] is None
        assert len(second_page["results"]) == 4
        actual = [row["id"] for row in first_page["results"] + second_page["results"]]
        assert actual == [str(first.pk), *tied_ids, str(last.pk)], ordering

    assert client().get(BASE + "me/tracks/", query).status_code == 401
    other_page = client(other).get(BASE + "me/tracks/", query).data
    assert [row["id"] for row in other_page["results"]] == [str(foreign.pk)]
    profile_url = BASE + f"users/{owner.username}/tracks/"
    for params, expected in (
        ({}, [public_newer, public_older]),
        ({"ordering": "created_at"}, [public_older, public_newer]),
    ):
        profile = client(other).get(profile_url, params)
        assert profile.status_code == 200
        assert [row["id"] for row in profile.data["results"]] == [str(row.pk) for row in expected]


def test_profile_tracks_respect_profile_privacy_separately_from_track_visibility(owner, other):
    a = track(owner, ready=True)
    track(owner)
    url = BASE + f"users/{owner.username}/tracks/"
    assert client().get(url).data["count"] == 1
    assert client(owner).get(url).data["count"] == 2
    owner.private = True
    owner.save()
    assert client(other).get(url).status_code == 404
    assert client(owner).get(url).data["count"] == 2
    # Explicit public track visibility does not silently change with profile privacy.
    assert client().get(BASE + f"tracks/{a.pk}/").status_code == 200


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"title": " "},
        {"title": "x" * 201},
        {"title": "ok", "visibility": "unlisted"},
        {"title": "ok", "description": "x" * 10001},
    ],
)
def test_playlist_metadata_validation(owner, payload):
    assert client(owner).post(BASE + "playlists/", payload).status_code == 400


def test_playlist_crud_owner_fields_library_and_membership_preservation(owner, other):
    c = client(owner)
    response = c.post(
        BASE + "playlists/",
        {"title": " Library ", "owner": str(other.pk), "revision": 20, "taken_down": True},
    )
    assert response.status_code == 201
    p = Playlist.objects.get(pk=response.data["id"])
    assert p.owner == owner and p.title == "Library" and p.revision == 0 and not p.taken_down
    a = track(owner)
    assert replace(c, p, 0, [a]).status_code == 200
    url = BASE + f"playlists/{p.pk}/"
    response = c.patch(url, {"title": "Renamed", "owner": str(other.pk)})
    assert response.status_code == 200 and response.data["tracks"] == [str(a.pk)]
    assert "updated_at" in response.data
    playlist(other)
    assert c.get(BASE + "me/playlists/").data["count"] == 1
    assert c.get(BASE + f"me/playlists/?owner={other.pk}").data["count"] == 0
    assert client(other).get(url).status_code == 404
    assert c.delete(url).status_code == 204
    assert Track.objects.filter(pk=a.pk, deleted=False).exists()
    assert c.get(url).status_code == 404 and client().get(BASE + "me/playlists/").status_code == 401


def test_incremental_add_move_remove_revisions_and_stable_membership_identity(owner):
    p = playlist(owner)
    c = client(owner)
    a, b, d = [track(owner, title=str(i)) for i in range(3)]
    assert c.post(items_url(p), {"revision": 0, "track": str(a.pk)}).data == {"revision": 1}
    first = PlaylistItem.objects.get(playlist=p)
    assert (
        c.post(items_url(p), {"revision": 1, "track": str(b.pk), "position": 0}).status_code == 200
    )
    assert c.post(items_url(p), {"revision": 2, "track": str(d.pk)}).status_code == 200
    assert list(p.items.values_list("track_id", flat=True)) == [b.pk, a.pk, d.pk]
    assert (
        c.patch(items_url(p), {"revision": 3, "track": str(d.pk), "position": 0}).status_code == 200
    )
    assert list(p.items.values_list("track_id", flat=True)) == [d.pk, b.pk, a.pk]
    assert (
        c.delete(items_url(p), {"revision": 4, "track": str(b.pk)}, format="json").status_code
        == 200
    )
    assert list(p.items.values_list("position", flat=True)) == [0, 1]
    retained = PlaylistItem.objects.get(playlist=p, track=a)
    assert retained.pk == first.pk and retained.created_at == first.created_at
    response = c.get(items_url(p))
    assert [row["track"] for row in response.data["results"]] == [str(d.pk), str(a.pk)]
    assert [row["position"] for row in response.data["results"]] == [0, 1]
    assert replace(c, p, 5, []).status_code == 200
    assert not p.items.exists() and Track.objects.count() == 3


@pytest.mark.parametrize(
    "method,payload",
    [
        ("post", {"position": -1}),
        ("post", {"position": 1}),
        ("post", {"track": "bad"}),
        ("post", {"revision": -1}),
        ("patch", {"position": 0}),
        ("delete", {}),
    ],
)
def test_invalid_membership_operations_are_atomic(owner, method, payload):
    p = playlist(owner)
    a = track(owner)
    data = {"revision": 0, "track": str(a.pk), **payload}
    response = getattr(client(owner), method)(items_url(p), data, format="json")
    assert response.status_code == 400
    p.refresh_from_db()
    assert p.revision == 0 and not p.items.exists()


def test_duplicate_stale_missing_and_invisible_tracks_leave_order_unchanged(owner, other):
    p = playlist(owner)
    a = track(owner)
    hidden = track(other)
    c = client(owner)
    assert replace(c, p, 0, [a]).status_code == 200
    for data, expected in [
        ({"revision": 1, "track": str(a.pk)}, 400),
        ({"revision": 0, "track": str(hidden.pk)}, 409),
        ({"revision": 1, "track": str(hidden.pk)}, 400),
        ({"revision": 1, "track": str(uuid.uuid4())}, 400),
    ]:
        assert c.post(items_url(p), data).status_code == expected
    assert replace(c, p, 1, [a, a]).status_code == 400
    assert list(p.items.values_list("track_id", flat=True)) == [a.pk]
    p.refresh_from_db()
    assert p.revision == 1


def test_public_playlist_filters_private_draft_deleted_and_hidden_positions(owner, other):
    p = playlist(owner, visibility="public")
    a, hidden, b = track(owner, ready=True), track(owner), track(owner, ready=True)
    assert replace(client(owner), p, 0, [a, hidden, b]).status_code == 200
    public = client().get(BASE + f"playlists/{p.pk}/")
    assert public.data["tracks"] == [str(a.pk), str(b.pk)]
    entries = client().get(items_url(p)).data
    assert entries["count"] == 2 and [row["position"] for row in entries["results"]] == [0, 1]
    assert str(hidden.pk) not in str(entries)
    a.status = "draft"
    a.save()
    assert client(other).get(BASE + f"playlists/{p.pk}/").data["tracks"] == [str(b.pk)]


def test_collaboration_roles_revocation_and_visible_position_edits(owner, other):
    p = playlist(owner, visibility="public")
    c = client(owner)
    a, hidden, b, d = (
        track(owner, ready=True),
        track(owner),
        track(owner, ready=True),
        track(owner, ready=True),
    )
    assert replace(c, p, 0, [a, hidden, b]).status_code == 200
    editor = client(other)
    meta = BASE + f"playlists/{p.pk}/"
    assert editor.post(items_url(p), {"revision": 1, "track": str(d.pk)}).status_code == 403
    assert c.put(meta + "collaborators/", {"user": str(other.pk)}).status_code == 204
    assert editor.patch(meta, {"title": "stolen"}).status_code == 403
    assert editor.delete(meta).status_code == 403
    assert editor.put(meta + "collaborators/", {"user": str(owner.pk)}).status_code == 403
    assert (
        editor.post(items_url(p), {"revision": 1, "track": str(d.pk), "position": 1}).status_code
        == 200
    )
    assert list(p.items.values_list("track_id", flat=True)) == [a.pk, hidden.pk, d.pk, b.pk]
    assert (
        editor.delete(
            items_url(p), {"revision": 2, "track": str(hidden.pk)}, format="json"
        ).status_code
        == 400
    )
    assert (
        editor.patch(items_url(p), {"revision": 2, "track": str(b.pk), "position": 0}).status_code
        == 200
    )
    assert [row["track"] for row in editor.get(items_url(p)).data["results"]] == [
        str(b.pk),
        str(a.pk),
        str(d.pk),
    ]
    assert (
        c.delete(meta + "collaborators/", {"user": str(other.pk)}, format="json").status_code == 204
    )
    assert (
        editor.patch(items_url(p), {"revision": 3, "track": str(a.pk), "position": 0}).status_code
        == 403
    )


def test_private_playlist_editor_does_not_get_private_track_access(owner, other):
    p = playlist(owner)
    p.collaborators.add(other)
    a = track(owner)
    assert replace(client(owner), p, 0, [a]).status_code == 200
    assert client(other).get(BASE + f"playlists/{p.pk}/").data["tracks"] == []
    assert client(other).get(BASE + f"tracks/{a.pk}/").status_code == 404
    assert client().get(BASE + f"playlists/{p.pk}/").status_code == 404
    assert client().get(items_url(p)).status_code == 404


def test_delete_track_compacts_all_playlists_and_invalidates_old_revisions(owner, other):
    a, b, d = [track(owner, ready=True, title=str(i)) for i in range(3)]
    p, q = playlist(owner), playlist(other, visibility="public")
    assert replace(client(owner), p, 0, [a, b, d]).status_code == 200
    assert replace(client(other), q, 0, [b, a]).status_code == 200
    assert client(owner).delete(BASE + f"tracks/{b.pk}/").status_code == 204
    for parent, expected in [(p, [a.pk, d.pk]), (q, [a.pk])]:
        parent.refresh_from_db()
        assert parent.revision == 2
        assert list(parent.items.values_list("track_id", flat=True)) == expected
        assert list(parent.items.values_list("position", flat=True)) == list(range(len(expected)))
    assert replace(client(other), q, 1, []).status_code == 409
    assert Track.objects.get(pk=b.pk).deleted
    assert client(owner).get(BASE + f"tracks/{b.pk}/").status_code == 404


def test_moderation_blocks_metadata_and_membership_writes(owner):
    a = track(owner)
    p = playlist(owner)
    c = client(owner)
    a.taken_down = True
    a.save()
    p.taken_down = True
    p.save()
    assert c.patch(BASE + f"tracks/{a.pk}/", {"title": "change"}).status_code == 403
    assert c.patch(BASE + f"playlists/{p.pk}/", {"title": "change"}).status_code == 403
    assert replace(c, p, 0, []).status_code == 403


@pytest.mark.parametrize(
    "model,values",
    [
        (Track, {"title": ""}),
        (Track, {"title": "ok", "status": "bad"}),
        (Track, {"title": "ok", "visibility": "bad"}),
        (Playlist, {"title": ""}),
        (Playlist, {"title": "ok", "visibility": "bad"}),
    ],
)
def test_database_catalog_constraints(owner, model, values):
    with pytest.raises(IntegrityError), transaction.atomic():
        model.objects.create(owner=owner, **values)


def test_admin_review_cannot_bypass_publication_or_ordering(owner):
    request = RequestFactory().get("/admin/")
    request.user = User.objects.create_superuser(
        username="reviewer", email="reviewer@example.com", password="temporary-test-password"
    )
    for model in (Track, Playlist, PlaylistItem):
        model_admin = admin.site._registry[model]
        assert not model_admin.has_add_permission(request)
        assert not model_admin.has_change_permission(request)
        assert not model_admin.has_delete_permission(request)
        assert model_admin.has_view_permission(request)


def test_artwork_rejects_urls_and_paths_without_fetching_remote_media(owner):
    for route in ("tracks/", "playlists/"):
        for value in ("https://example.com/image.jpg", "../../private-file"):
            assert (
                client(owner)
                .post(BASE + route, {"title": "Art", "artwork": value}, format="json")
                .status_code
                == 400
            )


def test_track_artist_reads_are_bounded_and_paginated(owner, other):
    for i in range(25):
        obj = track(owner, title=str(i))
        obj.artists.add(other)
    with CaptureQueriesContext(connection) as queries:
        response = client(owner).get(BASE + "me/tracks/")
    assert (
        response.status_code == 200
        and response.data["count"] == 25
        and len(response.data["results"]) == 20
    )
    assert len(queries) <= 4, [q["sql"] for q in queries]


def test_large_playlist_pagination_and_limit(owner):
    p = playlist(owner)
    tracks = Track.objects.bulk_create(
        [Track(owner=owner, title=f"Track {i}") for i in range(1000)]
    )
    c = client(owner)
    assert replace(c, p, 0, tracks).status_code == 200
    with CaptureQueriesContext(connection) as queries:
        response = c.get(items_url(p) + "?page=2&page_size=100")
    assert response.status_code == 200 and response.data["count"] == 1000
    assert [row["position"] for row in response.data["results"]] == list(range(100, 200))
    assert len(queries) <= 5, [q["sql"] for q in queries]
    extra = track(owner)
    assert c.post(items_url(p), {"revision": 1, "track": str(extra.pk)}).status_code == 400
    assert replace(c, p, 1, tracks + [extra]).status_code == 400
    assert p.items.count() == 1000


@pytest.mark.django_db(transaction=True)
def test_concurrent_playlist_edits_have_one_revision_winner(owner, other):
    p = playlist(owner)
    p.collaborators.add(other)
    a, b = track(owner, ready=True), track(owner, ready=True)

    def mutate(pair):
        user_id, track_id = pair
        close_old_connections()
        try:
            return (
                client(User.objects.get(pk=user_id))
                .post(items_url(p), {"revision": 0, "track": str(track_id)})
                .status_code
            )
        finally:
            close_old_connections()

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(mutate, [(owner.pk, a.pk), (other.pk, b.pk)])) == [200, 409]
    p.refresh_from_db()
    assert p.revision == 1 and p.items.count() == 1


@pytest.mark.django_db(transaction=True)
def test_append_racing_track_deletion_never_leaves_deleted_membership(owner, other):
    p = playlist(other)
    a = track(owner, ready=True)

    def operate(kind):
        close_old_connections()
        try:
            if kind == "delete":
                return (
                    client(User.objects.get(pk=owner.pk))
                    .delete(BASE + f"tracks/{a.pk}/")
                    .status_code
                )
            return (
                client(User.objects.get(pk=other.pk))
                .post(items_url(p), {"revision": 0, "track": str(a.pk)})
                .status_code
            )
        finally:
            close_old_connections()

    with ThreadPoolExecutor(max_workers=2) as pool:
        deletion, addition = list(pool.map(operate, ["delete", "add"]))
    assert deletion == 204 and addition in {200, 400, 409}
    assert not p.items.filter(track=a).exists()


def test_user_deletion_does_not_orphan_private_catalog(owner):
    a, p = track(owner), playlist(owner)
    PlaylistItem.objects.create(playlist=p, track=a, position=0)
    owner.delete()
    assert (
        not Track.objects.filter(pk=a.pk).exists() and not Playlist.objects.filter(pk=p.pk).exists()
    )


@pytest.mark.django_db(transaction=True)
def test_two_owners_delete_tracks_in_shared_playlist_without_fk_lock_cycle(owner, other):
    a, b, remaining = track(owner, ready=True), track(other, ready=True), track(owner, ready=True)
    p = playlist(owner)
    assert replace(client(owner), p, 0, [a, b, remaining]).status_code == 200

    def remove(pair):
        user_id, track_id = pair
        close_old_connections()
        try:
            return (
                client(User.objects.get(pk=user_id))
                .delete(BASE + f"tracks/{track_id}/")
                .status_code
            )
        finally:
            close_old_connections()

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert list(pool.map(remove, [(owner.pk, a.pk), (other.pk, b.pk)])) == [204, 204]
    assert list(p.items.values_list("track_id", "position")) == [(remaining.pk, 0)]
    p.refresh_from_db()
    assert p.revision == 3


def test_track_deletion_compacts_extreme_legacy_positions_without_overflow(owner):
    a, b = track(owner), track(owner)
    p = playlist(owner)
    PlaylistItem.objects.create(playlist=p, track=a, position=0)
    PlaylistItem.objects.create(playlist=p, track=b, position=2147483647)
    assert client(owner).delete(BASE + f"tracks/{a.pk}/").status_code == 204
    assert p.items.get(track=b).position == 0


def test_database_failure_after_membership_delete_rolls_back_order_and_revision(owner):
    from apps.catalog.services import edit_items

    p = playlist(owner)
    a, b = track(owner), track(owner)
    assert replace(client(owner), p, 0, [a, b]).status_code == 200
    before = list(p.items.values_list("id", "track_id", "position", "created_at"))
    # Inject an actual PostgreSQL constraint failure after the first new row,
    # not a mock of the service/transaction or a trivial pre-validation error.
    with connection.cursor() as cursor:
        cursor.execute(f"""
            CREATE FUNCTION nocta_test_membership_failure() RETURNS trigger LANGUAGE plpgsql AS $$
            BEGIN
                IF NEW.playlist_id = '{p.pk}'::uuid AND NEW.position = 1 THEN
                    RAISE EXCEPTION 'test insertion rejected' USING ERRCODE = '23514';
                END IF;
                RETURN NEW;
            END $$
        """)
        cursor.execute(
            "CREATE TRIGGER nocta_test_membership_failure BEFORE INSERT ON catalog_playlistitem FOR EACH ROW EXECUTE FUNCTION nocta_test_membership_failure()"
        )
    try:
        with pytest.raises(IntegrityError):
            edit_items(owner, p.pk, {"revision": 1, "tracks": [b.pk, a.pk]}, "PUT")
        assert list(p.items.values_list("id", "track_id", "position", "created_at")) == before
        p.refresh_from_db()
        assert p.revision == 1
    finally:
        with connection.cursor() as cursor:
            cursor.execute("DROP TRIGGER nocta_test_membership_failure ON catalog_playlistitem")
            cursor.execute("DROP FUNCTION nocta_test_membership_failure()")


def test_playlist_editor_capability_is_scoped_read_only(owner, other):
    p = playlist(owner, visibility="public")
    path = BASE + f"playlists/{p.pk}/"
    assert client(owner).get(path).data["can_edit_items"] is True
    assert client(other).get(path).data["can_edit_items"] is False
    assert client().get(path).data["can_edit_items"] is False
    p.collaborators.add(other)
    assert client(other).get(path).data["can_edit_items"] is True
    denied = client(other).patch(path, {"title": "Not allowed"}, format="json")
    assert denied.status_code == 403
    p.collaborators.remove(other)
    assert client(other).get(path).data["can_edit_items"] is False
    client(owner).patch(path, {"can_edit_items": False}, format="json")
    assert client(owner).get(path).data["can_edit_items"] is True


def test_shared_library_and_owner_roster_follow_live_membership(owner, other):
    p = playlist(owner)
    public = playlist(owner, visibility="public")
    playlist(other)
    outsider = User.objects.create_user(username="unrelated", email="unrelated@example.test")
    roster = f"{BASE}playlists/{p.pk}/collaborators/"
    shared = BASE + "me/playlists/shared/"
    admin_client, editor, stranger = client(owner), client(other), client(outsider)
    assert client().get(shared).status_code == 401
    assert editor.get(shared).data["count"] == 0
    for _ in range(2):
        assert admin_client.put(roster, {"user": str(other.pk)}).status_code == 204
    assert admin_client.get(roster).data["results"] == [
        {"id": str(other.pk), "username": other.username}
    ]
    assert editor.get(roster).status_code == 403
    assert stranger.get(roster).status_code == 404
    assert stranger.get(f"{BASE}playlists/{public.pk}/collaborators/").status_code == 403
    assert stranger.get(shared, {"owner": str(owner.pk)}).data["count"] == 0
    assert [entry["id"] for entry in editor.get(shared).data["results"]] == [str(p.pk)]
    other.private = True
    other.save(update_fields=["private"])
    assert admin_client.get(roster).data["results"][0]["username"] is None
    for _ in range(2):
        assert (
            admin_client.delete(roster, {"user": str(other.pk)}, format="json").status_code == 204
        )
    assert editor.get(shared).data["count"] == 0
    assert editor.get(f"{BASE}playlists/{p.pk}/").status_code == 404


def test_suspended_artist_credit_uses_same_policy_for_filters_and_write_response(owner, other):
    from apps.moderation.models import AccountEnforcement, Case

    song = track(owner, ready=True)
    song.artists.add(other)
    anonymous = client()
    catalog_url = BASE + f"tracks/?artists={other.pk}"
    detail_url = BASE + f"tracks/{song.pk}/"
    assert anonymous.get(catalog_url).data["count"] == 1
    assert anonymous.get(detail_url).data["artists"] == [str(other.pk)]

    case = Case.objects.create(category="abuse", account=other)
    AccountEnforcement.objects.create(
        case=case, actor=owner, account=other, kind="suspend", reason="Synthetic suspension"
    )
    assert anonymous.get(catalog_url).data["count"] == 0
    assert anonymous.get(detail_url).data["artists"] == []
    authenticated = client(owner)
    assert authenticated.get(BASE + f"me/tracks/?artists={other.pk}").data["count"] == 0
    edited = authenticated.patch(detail_url, {"title": "Updated"})
    assert edited.status_code == 200
    assert edited.data["artists"] == edited.data["artist_details"] == []
    assert song.artists.filter(pk=other.pk).exists()

    AccountEnforcement.objects.filter(case=case).update(ended_at=case.created_at)
    assert anonymous.get(catalog_url).data["count"] == 1
