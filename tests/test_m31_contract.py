"""Runtime, schema and query-budget regressions for the additive M3.1 contract."""

from copy import deepcopy

import pytest
from tests.rights_helpers import attest_current
from django.contrib.auth import get_user_model
from django.db import connection
from django.test.utils import CaptureQueriesContext
from drf_spectacular.generators import SchemaGenerator
from jsonschema import Draft7Validator
from rest_framework.test import APIClient

from apps.audio.models import AudioAsset
from apps.catalog.models import Playlist, Track

pytestmark = pytest.mark.django_db


@pytest.fixture
def catalog():
    users = get_user_model()
    owner = users.objects.create_user(
        username="night_owner", email="owner@example.test", verified=True
    )
    artist = users.objects.create_user(
        username="night_artist",
        email="artist@example.test",
        first_name="Night",
        last_name="Artist",
        avatar="avatar.png",
    )
    private = users.objects.create_user(
        username="private_credit", email="private@example.test", private=True
    )
    inactive = users.objects.create_user(
        username="inactive_credit", email="inactive@example.test", is_active=False
    )
    tracks = []
    for number in range(14):
        track = Track.objects.create(
            owner=owner,
            title=f"Night track {number}",
            genre="ambient",
            tags=["night"],
            status="published",
            visibility="public",
            artwork="cover.png" if number else "",
        )
        track.artists.add(artist, owner, private, inactive)
        AudioAsset.objects.create(
            track=track,
            state="ready",
            original_key="fixture",
            playback_key="fixture",
            original_bytes=1,
            reserved_bytes=1,
            duration=60,
        )
        tracks.append(track)
    Playlist.objects.create(
        owner=owner, title="Night playlist", visibility="public", artwork="playlist.png"
    )
    return APIClient(), owner, artist, private, inactive, tracks


@pytest.fixture(scope="module")
def schema():
    return SchemaGenerator().get_schema(request=None, public=True)


def json_schema(value):
    """Translate OAS3 nullable into JSON Schema while retaining internal references."""
    if isinstance(value, list):
        return [json_schema(item) for item in value]
    if not isinstance(value, dict):
        return value
    result = {key: json_schema(item) for key, item in value.items() if key != "nullable"}
    return {"anyOf": [result, {"type": "null"}]} if value.get("nullable") else result


def validate_response(schema, path, payload):
    response = schema["paths"][path]["get"]["responses"]["200"]["content"]["application/json"][
        "schema"
    ]
    document = json_schema(deepcopy(schema))
    document.update(json_schema(response))
    Draft7Validator(document).validate(payload)


def test_track_identity_is_additive_and_respects_credit_visibility(catalog):
    client, owner, artist, private, inactive, tracks = catalog
    response = client.get(f"/api/v1/tracks/{tracks[0].pk}/")
    assert response.status_code == 200
    assert set(response.data["artists"]) == {str(owner.pk), str(artist.pk)}
    details = {item["id"]: item for item in response.data["artist_details"]}
    assert details[str(artist.pk)] == {
        "id": str(artist.pk),
        "name": "Night Artist",
        "username": "night_artist",
        "avatar_url": "/api/v1/users/night_artist/avatar/",
    }
    assert details[str(owner.pk)]["name"] == "night_owner"
    assert details[str(owner.pk)]["avatar_url"] is None
    assert str(private.pk) not in details and str(inactive.pk) not in details
    client.force_authenticate(private)
    own = client.get(f"/api/v1/tracks/{tracks[0].pk}/").data
    assert str(private.pk) in {item["id"] for item in own["artist_details"]}
    client.force_authenticate(owner)
    attest_current(client, f"/api/v1/tracks/{tracks[0].pk}/")
    changed = client.patch(
        f"/api/v1/tracks/{tracks[0].pk}/",
        {"artists": [str(artist.pk)], "artist_details": [{"name": "forged"}]},
        format="json",
    )
    assert changed.status_code == 200
    assert changed.data["artists"] == [str(artist.pk)]
    assert changed.data["artist_details"][0]["name"] == "Night Artist"


def test_empty_credits_remain_an_empty_array(catalog):
    client, _, _, _, _, tracks = catalog
    tracks[0].artists.clear()
    result = client.get(f"/api/v1/tracks/{tracks[0].pk}/").data
    assert result["artists"] == [] and result["artist_details"] == []


@pytest.mark.parametrize("kind", ["track", "artist", "profile", "playlist", "all"])
def test_search_images_are_kind_specific_and_nullable(catalog, schema, kind):
    client, owner, artist, _, _, tracks = catalog
    response = client.get("/api/v1/search/", {"q": "night", "type": kind, "page_size": 100})
    assert response.status_code == 200
    for result in response.data["results"]:
        image = result["image_url"]
        if result["kind"] == "track":
            assert image == (
                None
                if result["entity_id"] == str(tracks[0].pk)
                else f"/api/v1/tracks/{result['entity_id']}/artwork/"
            )
        elif result["kind"] in {"artist", "profile"}:
            assert image == (
                "/api/v1/users/night_artist/avatar/"
                if result["entity_id"] == str(artist.pk)
                else None
            )
        else:
            assert image == f"/api/v1/playlists/{result['entity_id']}/artwork/"
        assert "image_reference" not in result and "image_identity" not in result
    assert response.data["results"]
    validate_response(schema, "/api/v1/search/", response.data)


def test_hidden_artwork_is_not_searchable(catalog):
    client, _, _, _, _, tracks = catalog
    hidden = tracks[1]
    hidden.visibility = "private"
    hidden.save(update_fields=["visibility"])
    results = client.get("/api/v1/search/", {"q": "night", "type": "track"}).data["results"]
    assert str(hidden.pk) not in {item["entity_id"] for item in results}
    assert client.get(f"/api/v1/tracks/{hidden.pk}/artwork/").status_code == 404


def test_browse_schema_matches_real_pagination_and_filters(catalog, schema):
    client, _, _, _, _, _ = catalog
    for path in ["/api/v1/discovery/", "/api/v1/discovery/tracks/"]:
        operation = schema["paths"][path]["get"]
        params = {item["name"]: item["schema"] for item in operation["parameters"]}
        assert params["page"]["type"] == "integer" and params["page"]["minimum"] == 1
        assert params["page_size"] == {
            "type": "integer",
            "maximum": 100,
            "minimum": 1,
            "default": 20,
        }
        assert params["mode"]["default"] == "recent"
        assert params["duration_min"]["type"] == "number"
        assert params["artist"]["format"] == "uuid"
        response = client.get(path, {"page": 1, "page_size": 3, "genre": "ambient", "tag": "night"})
        assert response.status_code == 200
        assert response.data["count"] == 14 and len(response.data["results"]) == 3
        assert "genre=ambient" in response.data["next"] and "tag=night" in response.data["next"]
        validate_response(schema, path, response.data)
        assert "404" in operation["responses"]
        assert client.get(path, {"page": 999}).status_code == 404


def test_artist_metadata_does_not_add_per_track_queries(catalog):
    client = catalog[0]
    path = "/api/v1/discovery/tracks/"
    client.get(path)
    with CaptureQueriesContext(connection) as small:
        assert client.get(path, {"page_size": 1}).status_code == 200
    with CaptureQueriesContext(connection) as large:
        assert client.get(path, {"page_size": 14}).status_code == 200
    assert len(large) == len(small)
    assert len(large) <= 10
