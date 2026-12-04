"""Wire-level checks for the API completion changes."""

import json
import re
from io import BytesIO
from pathlib import Path

import pytest
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import resolve
from PIL import Image
from rest_framework.test import APIClient

from apps.audio.models import AudioAsset
from apps.catalog.models import Track
from tests.moderation_helpers import authenticate_staff
from tests import test_moderation_security
from tests.test_m31_contract import validate_response

moderation_world = test_moderation_security.world

BASE = "/api/v1"
SCHEMA = json.loads((Path(__file__).resolve().parents[1] / "docs/openapi.json").read_text())
pytestmark = pytest.mark.django_db


@pytest.mark.parametrize("endpoint", ["search", "discovery/tracks"])
def test_duration_filter_rejects_non_finite_values(endpoint):
    response = APIClient().get(f"{BASE}/{endpoint}/", {"q": "studio", "duration_min": "NaN"})
    assert response.status_code == 400
    assert "duration_min" in response.json()["error"]["details"]


@pytest.mark.parametrize("page", ["2", "invalid"])
def test_empty_search_uses_the_same_pagination_rules(page):
    response = APIClient().get(f"{BASE}/search/", {"page": page})
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_search_filter_schema_matches_runtime_types():
    operation = SCHEMA["paths"][f"{BASE}/search/"]["get"]
    params = {entry["name"]: entry["schema"] for entry in operation["parameters"]}
    assert params["artist"] == {"type": "string", "format": "uuid"}
    assert params["published_after"] == {"type": "string", "format": "date-time"}
    assert params["duration_max"] == {
        "type": "number",
        "format": "double",
        "minimum": 0,
        "maximum": 3600,
    }
    assert set(params["ordering"]["enum"]) == {
        "relevance",
        "recent",
        "oldest",
        "popular",
        "trending",
    }
    client = APIClient()
    for data in ({"ordering": "title"}, {"artist": "invalid"}, {"published_after": "invalid"}):
        response = client.get(f"{BASE}/search/", {"q": "studio", **data})
        assert response.status_code == 400
        assert set(data) <= response.json()["error"]["details"].keys()


@pytest.fixture
def listener():
    return get_user_model().objects.create_user(
        username="contract-listener",
        email="contract-listener@example.test",
        password="Local-contract-test-password-2026",
        verified=True,
    )


def test_auth_token_success_and_error_match_openapi(listener):
    client = APIClient()
    login = f"{BASE}/auth/login/"
    response = client.post(
        login, {"username": listener.username, "password": "wrong"}, format="json"
    )
    assert response.status_code == 401
    validate_response(SCHEMA, login, response.json(), method="post", status=401)
    response = client.post(
        login,
        {"username": listener.username, "password": "Local-contract-test-password-2026"},
        format="json",
    )
    assert response.status_code == 200 and response.headers["Cache-Control"] == "no-store"
    assert set(response.json()) == {"refresh", "access"}
    validate_response(SCHEMA, login, response.json(), method="post")
    refresh = f"{BASE}/auth/refresh/"
    response = client.post(refresh, {"refresh": response.json()["refresh"]}, format="json")
    assert response.status_code == 200 and set(response.json()) == {"refresh", "access"}
    validate_response(SCHEMA, refresh, response.json(), method="post")


def test_request_body_errors_match_openapi(settings):
    settings.DATA_UPLOAD_MAX_MEMORY_SIZE = 128
    client = APIClient()
    path = f"{BASE}/auth/password-reset/"
    for response, code, status in (
        (
            client.post(
                path, {"email": "listener@example.test", "extra": "x" * 256}, format="json"
            ),
            "request_too_large",
            413,
        ),
        (client.post(path, "plain", content_type="text/plain"), "unsupported_media_type", 415),
    ):
        assert response.status_code == status and response.json()["error"]["code"] == code
        validate_response(SCHEMA, path, response.json(), method="post", status=status)


def test_stream_head_and_missing_bytes_contract(listener, tmp_path, settings):
    settings.MEDIA_ROOT = tmp_path
    track = Track.objects.create(
        owner=listener, title="Playable fixture", visibility="public", status="published"
    )
    key = "playback/contract.mp3"
    AudioAsset.objects.create(
        track=track,
        state="ready",
        original_key="originals/contract",
        playback_key=key,
        original_bytes=8,
        reserved_bytes=8,
    )
    client = APIClient()
    path = f"{BASE}/tracks/{track.pk}/stream/"
    template = f"{BASE}/tracks/{{id}}/stream/"
    response = client.get(path)
    assert response.status_code == 503
    validate_response(SCHEMA, template, response.json(), status=503)
    response = client.head(path)
    assert response.status_code == 503 and response.content == b""

    file = tmp_path / key
    file.parent.mkdir(exist_ok=True)
    file.write_bytes(b"fixture")
    response = client.head(path, HTTP_RANGE="bytes=0-1")
    assert response.status_code == 200
    assert response.headers["Content-Type"] == "audio/mpeg"
    assert response.headers["Content-Length"] == "7"
    assert response.headers["Accept-Ranges"] == "bytes"
    assert response.headers["Cache-Control"] == "private, no-store"
    assert "Content-Range" not in response.headers and b"".join(response.streaming_content) == b""
    head = SCHEMA["paths"][template]["head"]["responses"]
    assert "content" not in head["200"] and "206" not in head and "416" not in head
    assert (
        set(("Accept-Ranges", "Content-Length", "ETag", "Last-Modified"))
        <= head["200"]["headers"].keys()
    )


def test_documented_operations_resolve_to_their_http_handlers():
    operation_ids = set()
    for template, methods in SCHEMA["paths"].items():
        kwargs = {"username": "contract-user", "id": "00000000-0000-4000-8000-000000000001"}
        match = resolve(template.format(**kwargs))
        endpoint = match.func.cls(**match.func.initkwargs)
        for method, operation in methods.items():
            name = operation["operationId"]
            assert name not in operation_ids
            operation_ids.add(name)
            actions = getattr(match.func, "actions", None)
            assert (
                method in actions
                if actions is not None
                else method.upper() in endpoint.allowed_methods
            )


PROTECTED_METHODS = [
    pytest.param(method, path, id=operation["operationId"])
    for path, methods in SCHEMA["paths"].items()
    for method, operation in methods.items()
    if operation.get("security") and all(operation["security"])
]


@pytest.mark.parametrize(("method", "template"), PROTECTED_METHODS)
def test_required_credentials_match_unauthenticated_http(method, template):
    path = re.sub(r"{[^}]+}", "00000000-0000-4000-8000-000000000001", template)
    response = APIClient().generic(method.upper(), path)
    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"].startswith("Bearer ")
    assert response.json()["error"]["code"] == "not_authenticated"


def contract_request(client, method, template, *, status=200, data=None, **path_values):
    path = template.format(**path_values)
    response = getattr(client, method)(path, data, format="json")
    assert response.status_code == status, (method, template, getattr(response, "data", None))
    if status != 204:
        validate_response(SCHEMA, template, response.json(), method=method, status=status)
        return response.json()


@pytest.mark.django_db(transaction=True)
def test_catalog_media_and_playlist_revision_responses(listener, tmp_path, settings):
    settings.MEDIA_ROOT = tmp_path
    client = APIClient()
    client.force_authenticate(listener)
    contract_request(client, "put", f"{BASE}/me/", data={"biography": "Updated"})
    track = contract_request(
        client, "post", f"{BASE}/tracks/", status=201, data={"title": "Draft fixture"}
    )
    assert track["audio_state"] is None and track["duration"] is None
    track = contract_request(
        client,
        "put",
        f"{BASE}/tracks/{{id}}/",
        id=track["id"],
        data={"title": "Complete metadata update"},
    )
    upload = contract_request(
        client,
        "post",
        f"{BASE}/tracks/{{id}}/uploads/",
        id=track["id"],
        status=201,
        data={"expected_bytes": 64},
    )
    assert upload["version"] is None
    version_schema = SCHEMA["components"]["schemas"]["UploadStatus"]["properties"]["version"]
    assert {"type": "object", "nullable": True, "enum": [None]} in version_schema["anyOf"]

    audio = AudioAsset.objects.create(
        track_id=track["id"],
        state="ready",
        original_key="originals/local",
        original_bytes=8,
        reserved_bytes=0,
        waveform=[0, 0.5],
    )
    contract_request(client, "get", f"{BASE}/tracks/{{id}}/audio/", id=track["id"])
    waveform = contract_request(client, "get", f"{BASE}/tracks/{{id}}/waveform/", id=track["id"])
    assert waveform["duration"] is None
    playlist = contract_request(
        client, "post", f"{BASE}/playlists/", status=201, data={"title": "First draft"}
    )
    playlist = contract_request(
        client,
        "put",
        f"{BASE}/playlists/{{id}}/",
        id=playlist["id"],
        data={"title": "Updated playlist"},
    )
    playlist_id = playlist["id"]
    template = f"{BASE}/playlists/{{id}}/items/"
    revision = contract_request(
        client,
        "post",
        template,
        id=playlist_id,
        data={"track": track["id"], "revision": playlist["revision"]},
    )
    body = {"track": track["id"], "revision": revision["revision"]}
    assert SCHEMA["paths"][template]["delete"]["requestBody"]["required"]
    contract_request(client, "delete", template, id=playlist_id, data=body)
    contract_request(client, "delete", template, id=playlist_id, data=body, status=409)
    contract_request(client, "get", f"{BASE}/playlists/{{id}}/share/", id=playlist_id)

    artwork = BytesIO()
    Image.new("RGB", (4, 4), "black").save(artwork, "PNG")
    result = client.patch(
        f"{BASE}/playlists/{playlist_id}/",
        {"artwork": SimpleUploadedFile("cover.png", artwork.getvalue(), "image/png")},
        format="multipart",
    )
    assert result.status_code == 200
    template = f"{BASE}/playlists/{{id}}/artwork/"
    response = client.get(template.format(id=playlist_id))
    assert response.status_code == 200 and response.headers["Content-Type"] == "image/png"
    assert "image/*" in SCHEMA["paths"][template]["get"]["responses"]["200"]["content"]
    response.close()
    assert APIClient().get(template.format(id=playlist_id)).status_code == 404
    contract_request(client, "delete", f"{BASE}/tracks/{{id}}/audio/", id=track["id"], status=204)
    assert not AudioAsset.objects.filter(pk=audio.pk).exists()


def test_discovery_and_social_wire_formats(listener):
    owner = get_user_model().objects.create_user(
        username="contract-artist", email="contract-artist@example.test", verified=True
    )
    track = Track.objects.create(
        owner=owner, title="Night session", status="published", visibility="public"
    )
    AudioAsset.objects.create(
        track=track,
        state="ready",
        duration=12,
        original_key="fixture",
        original_bytes=8,
        reserved_bytes=0,
    )
    client = APIClient()
    client.force_authenticate(owner)
    contract_request(
        client,
        "post",
        f"{BASE}/playlists/",
        status=201,
        data={"title": "Night collection", "visibility": "public"},
    )
    client.force_authenticate(listener)
    for endpoint in ("artists", "playlists"):
        rows = contract_request(client, "get", f"{BASE}/discovery/{endpoint}/")
        assert rows["count"] == 1
    playlist_parameters = {
        parameter["name"]: parameter["schema"]
        for parameter in SCHEMA["paths"][f"{BASE}/discovery/playlists/"]["get"]["parameters"]
    }
    assert playlist_parameters["creator"]["format"] == "uuid"
    assert "oldest" in playlist_parameters["ordering"]["enum"]
    assert (
        client.get(f"{BASE}/discovery/playlists/", {"ordering": "unsupported"}).status_code == 400
    )
    contract_request(
        client, "put", f"{BASE}/users/{{username}}/follow/", username=owner.username, status=204
    )
    for kind in ("like", "repost"):
        contract_request(client, "put", f"{BASE}/tracks/{{id}}/{kind}/", id=track.pk, status=204)
        rows = contract_request(client, "get", f"{BASE}/me/{kind}s/")
        assert rows["count"] == 1
    for endpoint in ("activity", "followers", "following"):
        contract_request(
            client, "get", f"{BASE}/users/{{username}}/{endpoint}/", username=listener.username
        )
    comment = contract_request(
        client,
        "post",
        f"{BASE}/tracks/{{id}}/comments/",
        id=track.pk,
        status=201,
        data={"body": "Good session"},
    )
    contract_request(
        client,
        "put",
        f"{BASE}/comments/{{id}}/",
        id=comment["id"],
        data={"body": "Edited"},
    )
    client.force_authenticate(owner)
    contract_request(
        client, "put", f"{BASE}/users/{{username}}/follow/", username=listener.username, status=204
    )
    feed = contract_request(client, "get", f"{BASE}/feed/")
    assert any(
        row["track_title"] == track.title and row["playlist_title"] is None
        for row in feed["results"]
    )
    inbox = contract_request(client, "get", f"{BASE}/notifications/")
    assert inbox["count"]
    notice = inbox["results"][0]["id"]
    contract_request(client, "get", f"{BASE}/notifications/{{id}}/", id=notice)
    client.force_authenticate(listener)
    contract_request(
        client,
        "post",
        f"{BASE}/notifications/read/",
        data={"ids": [notice]},
        status=404,
    )


def test_staff_and_report_wire_formats(moderation_world):
    owner, reporter, staff, track = moderation_world
    client = APIClient()
    client.force_authenticate(reporter)
    report = contract_request(
        client,
        "post",
        f"{BASE}/reports/",
        status=201,
        data={"track": str(track.pk), "reason": "spam", "details": "Local policy fixture"},
    )
    contract_request(client, "get", f"{BASE}/reports/")
    contract_request(client, "get", f"{BASE}/reports/{{id}}/", id=report["id"])
    contract_request(client, "get", f"{BASE}/media/health/", status=403)
    authenticate_staff(client, staff)
    contract_request(client, "get", f"{BASE}/media/health/")
    case = contract_request(client, "get", f"{BASE}/staff/cases/")["results"][0]
    case_id = case["id"]
    case = contract_request(
        client,
        "post",
        f"{BASE}/staff/cases/{{id}}/transition/",
        id=case_id,
        data={"revision": case["revision"], "state": "investigating", "note": "Review"},
    )
    action = contract_request(
        client,
        "post",
        f"{BASE}/staff/cases/{{id}}/enforce/",
        id=case_id,
        status=201,
        data={
            "revision": case["revision"],
            "scope": "content",
            "kind": "hide",
            "reason": "Reviewed",
            "confirm": True,
        },
    )
    client.force_authenticate(owner)
    appeal = contract_request(
        client,
        "post",
        f"{BASE}/appeals/",
        status=201,
        data={"content_action": action["id"], "reason": "Review the decision"},
    )
    contract_request(client, "get", f"{BASE}/appeals/")
    reviewer = get_user_model().objects.create_user(
        username="contract-reviewer", email="contract-reviewer@example.test", is_staff=True
    )
    authenticate_staff(client, reviewer)
    contract_request(client, "get", f"{BASE}/staff/appeals/")
    detail = contract_request(client, "get", f"{BASE}/staff/appeals/{{id}}/", id=appeal["id"])
    contract_request(
        client,
        "post",
        f"{BASE}/staff/appeals/{{id}}/decide/",
        id=appeal["id"],
        data={
            "revision": detail["case"]["revision"],
            "state": "upheld",
            "note": "Independent review",
        },
    )
    case = contract_request(client, "get", f"{BASE}/staff/cases/{{id}}/", id=case_id)
    contract_request(
        client,
        "post",
        f"{BASE}/staff/cases/{{id}}/restore/",
        id=case_id,
        data={
            "revision": case["revision"],
            "scope": "content",
            "action": action["id"],
            "confirm": True,
            "reason": "Restore on updated evidence",
        },
    )
    event = contract_request(client, "get", f"{BASE}/staff/audit/")["results"][0]
    contract_request(client, "get", f"{BASE}/staff/audit/{{id}}/", id=event["id"])


def test_complaint_visibility_and_staff_decision_contract(moderation_world):
    owner, reporter, staff, track = moderation_world
    client = APIClient()
    client.force_authenticate(reporter)
    complaint = contract_request(
        client,
        "post",
        f"{BASE}/copyright-complaints/",
        status=201,
        data={
            "track": str(track.pk),
            "key": "contract-complaint",
            "contact_email": "private@example.test",
            "claimant_name": "Test claimant",
            "rights_holder": "Test claimant",
            "work": "Fixture",
            "description": "Fixture",
            "signature": "Test claimant",
            "declarations": {"authority": True, "good_faith": True},
        },
    )
    ident = complaint["id"]
    contract_request(client, "get", f"{BASE}/copyright-complaints/")
    assert "contact_email" not in contract_request(
        client, "get", f"{BASE}/copyright-complaints/{{id}}/", id=ident
    )
    client.force_authenticate(owner)
    contract_request(client, "get", f"{BASE}/copyright-complaints/{{id}}/", id=ident, status=404)
    authenticate_staff(client, staff)
    contract_request(client, "get", f"{BASE}/staff/copyright/")
    internal = contract_request(client, "get", f"{BASE}/staff/copyright/{{id}}/", id=ident)
    assert internal["contact_email"] == "private@example.test"
    contract_request(
        client,
        "post",
        f"{BASE}/staff/copyright/{{id}}/decide/",
        id=ident,
        data={"revision": internal["revision"], "state": "review", "note": "Fixture review"},
    )
