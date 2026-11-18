import pytest
from django.conf import settings
from apps.audio import uploads

pytest_plugins = ["tests.test_social_milestone"]

pytestmark = pytest.mark.django_db


def test_configuration_uses_server_settings_and_requires_auth(social):
    c, owner, actor, other, track = social
    response = c.get("/api/v1/me/upload-settings/")
    assert response.status_code == 200
    assert response.data["max_audio_bytes"] == settings.MAX_AUDIO_BYTES
    assert response.data["max_audio_seconds"] == settings.MAX_AUDIO_SECONDS
    assert response.data["upload_reserve_bytes"] == uploads.UPLOAD_RESERVE_BYTES
    assert response.data["max_artwork_bytes"] == 5 * 1024 * 1024
    c.force_authenticate(None)
    assert c.get("/api/v1/me/upload-settings/").status_code == 401


def test_upload_recovery_is_owned_paginated_and_has_no_storage_paths(social):
    c, owner, actor, other, track = social
    session = uploads.initiate(owner, track.pk, 20, key="recovery", replace=True)
    c.force_authenticate(owner)
    response = c.get(f"/api/v1/me/uploads/?track={track.pk}")
    assert response.status_code == 200 and response.data["count"] == 1
    row = response.data["results"][0]
    assert row["id"] == str(session.pk)
    assert row["track_title"] == track.title
    assert row["retries_remaining"] == 3 and row["cancel_allowed"] is True
    assert row["retry_allowed"] is False
    assert not any(
        key in row for key in ["staging_key", "reserved_bytes", "expected_sha256", "user"]
    )
    assert c.get("/api/v1/me/uploads/?state=pending").data["count"] == 1
    assert c.get("/api/v1/me/uploads/?state=ready").data["count"] == 0
    assert c.get("/api/v1/me/uploads/?state=bogus").status_code == 400
    assert c.get("/api/v1/me/uploads/?track=invalid").status_code == 400
    c.force_authenticate(other)
    assert c.get(f"/api/v1/me/uploads/?track={track.pk}").data["count"] == 0
    assert c.get(f"/api/v1/uploads/{session.pk}/").status_code == 404
    c.force_authenticate(None)
    assert c.get("/api/v1/me/uploads/").status_code == 401


def test_recovery_cancellation_and_readonly_retry_hints(social):
    c, owner, actor, other, track = social
    session = uploads.initiate(owner, track.pk, 20, replace=True)
    c.force_authenticate(owner)
    assert c.delete(f"/api/v1/uploads/{session.pk}/").status_code == 204
    row = c.get("/api/v1/me/uploads/").data["results"][0]
    assert row["state"] == "cancelled" and row["cancel_allowed"] is False
    assert row["retry_allowed"] is False
    assert c.post(f"/api/v1/uploads/{session.pk}/retry/").status_code == 409


def test_audio_state_filter_does_not_widen_owned_track_scope(social):
    c, owner, actor, other, track = social
    c.force_authenticate(owner)
    assert c.get("/api/v1/me/tracks/?audio_state=ready").data["count"] == 1
    assert c.get("/api/v1/me/tracks/?audio_state=processing").data["count"] == 0
    assert c.get("/api/v1/me/tracks/?audio_state=invented").status_code == 400
    c.force_authenticate(actor)
    assert c.get(f"/api/v1/me/tracks/?audio_state=ready&owner={owner.pk}").data["count"] == 0
