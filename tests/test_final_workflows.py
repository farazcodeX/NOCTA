"""Cross-application workflows use real JWTs, PostgreSQL and a separate decoder worker."""

import hashlib
import os
import re
import subprocess
import sys
import time
import pytest
from django.contrib.auth import get_user_model
from django.core import mail
from django.core.cache import cache
from django.core.management import call_command
from django.db import connection
from django_otp.oath import totp
from django_otp.plugins.otp_totp.models import TOTPDevice
from rest_framework.test import APIClient
from apps.audio.models import AudioAsset, MediaVersion
from apps.moderation.models import Case, Evidence, AuditEvent
from tests.rights_helpers import declaration

pytestmark = pytest.mark.django_db(transaction=True)
PASSWORD = "Final-Integration-Only-Password-8264!"


@pytest.fixture
def environment(tmp_path, settings):
    cache.clear()
    settings.MEDIA_ROOT = tmp_path / "media"
    settings.MEDIA_ROOT.mkdir(mode=0o700)
    return tmp_path


def join(name):
    c = APIClient()
    response = c.post(
        "/api/v1/auth/register/",
        {"username": name, "email": name + "@example.test", "password": PASSWORD},
    )
    assert response.status_code == 201, response.data
    identity = response.data["id"]
    assert (
        c.post("/api/v1/auth/verification/", {"email": name + "@example.test"}).status_code == 202
    )
    token = re.search(r"API: ([A-Za-z0-9_-]+)", mail.outbox[-1].body).group(1)
    assert c.post("/api/v1/auth/verification/confirm/", {"token": token}).status_code == 204
    response = c.post("/api/v1/auth/login/", {"username": name, "password": PASSWORD})
    assert response.status_code == 200, response.data
    pair = response.data
    c.credentials(HTTP_AUTHORIZATION="Bearer " + pair["access"])
    return c, identity, pair


def work(settings):
    db = connection.settings_dict
    env = {
        **os.environ,
        "DJANGO_SETTINGS_MODULE": "nocta.settings.test",
        "POSTGRES_DB": db["NAME"],
        "POSTGRES_USER": db["USER"],
        "POSTGRES_PASSWORD": db["PASSWORD"],
        "POSTGRES_HOST": db["HOST"],
        "POSTGRES_PORT": str(db["PORT"]),
        "NOCTA_MEDIA_ROOT": str(settings.MEDIA_ROOT),
    }
    result = subprocess.run(
        [sys.executable, "manage.py", "process_audio", "--once"],
        env=env,
        capture_output=True,
        timeout=40,
    )
    assert result.returncode == 0, "Separate audio worker failed"


def upload(c, track, content, settings, key="first", replace=False):
    from django.core.files.uploadedfile import SimpleUploadedFile

    response = c.post(
        f"/api/v1/tracks/{track}/uploads/",
        {
            "expected_bytes": len(content),
            "sha256": hashlib.sha256(content).hexdigest(),
            "replace": replace,
            "rights_declaration": declaration(),
        },
        HTTP_IDEMPOTENCY_KEY=key,
        format="json",
    )
    assert response.status_code == 201, response.data
    path = f"/api/v1/uploads/{response.data['id']}/"
    assert (
        c.put(
            path + "content/", {"file": SimpleUploadedFile("tone.wav", content)}, format="multipart"
        ).status_code
        == 200
    )
    assert c.post(path + "complete/").status_code == 202
    work(settings)
    return c.get(path)


def publish(c, artist, root, settings, title="Quartz integrated music"):
    response = c.post(
        "/api/v1/tracks/",
        {
            "title": title,
            "artists": [artist],
            "genre": "ambient",
            "tags": ["quartz"],
            "visibility": "public",
        },
        format="json",
    )
    assert response.status_code == 201, response.data
    pk = response.data["id"]
    source = root / "synthetic.wav"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=duration=0.3", "-y", str(source)],
        check=True,
        capture_output=True,
    )
    assert upload(c, pk, source.read_bytes(), settings, key=title).data["state"] == "ready"
    assert c.post(f"/api/v1/tracks/{pk}/publication/", {"status": "published"}).status_code == 200
    return pk, source.read_bytes()


def staff_client(name, root):
    User = get_user_model()
    user = User.objects.create_superuser(
        username=name, email=name + "@example.test", password=PASSWORD
    )
    call_command(
        "enroll_staff_mfa",
        actor=name,
        target=name,
        output=str(root / (name + ".txt")),
        reason="Independent identity verified for synthetic drill",
        confirm=True,
    )
    device = TOTPDevice.objects.get(user=user)
    c = APIClient()
    pair = c.post("/api/v1/auth/login/", {"username": name, "password": PASSWORD}).data
    c.credentials(HTTP_AUTHORIZATION="Bearer " + pair["access"])
    assert (
        c.post(
            "/api/v1/staff/mfa/",
            {
                "password": PASSWORD,
                "device": device.persistent_id,
                "token": str(totp(device.bin_key)),
            },
        ).status_code
        == 200
    )
    return c, user


def test_artist_playlist_listener_social_and_failed_replacement(environment, settings):
    artist, artist_id, _ = join("finalartist")
    assert (
        artist.patch(
            "/api/v1/me/",
            {"biography": "Independent artist", "first_name": "Artist"},
            format="json",
        ).status_code
        == 200
    )
    first, source = publish(artist, artist_id, environment, settings)
    second, _ = publish(artist, artist_id, environment, settings, "Second integrated track")
    listener, listener_id, _ = join("finallistener")
    found = listener.get("/api/v1/search/", {"q": "Quartz", "type": "track"})
    assert found.status_code == 200 and found.data["count"] >= 1
    assert listener.get("/api/v1/discovery/tracks/").data["count"] == 2
    playlist = artist.post(
        "/api/v1/playlists/", {"title": "Integrated playlist", "visibility": "public"}
    ).data
    path = f"/api/v1/playlists/{playlist['id']}/"
    revision = playlist["revision"]
    for pk in [first, second]:
        r = artist.post(path + "items/", {"track": pk, "revision": revision})
        assert r.status_code == 200, r.data
        revision = r.data["revision"]
    r = artist.put(
        path + "items/", {"tracks": [second, first], "revision": revision}, format="json"
    )
    assert r.status_code == 200, r.data
    assert [
        row["track"]["id"] if isinstance(row["track"], dict) else row["track"]
        for row in artist.get(path + "items/").data["results"]
    ] == [second, first]
    assert artist.put(path + "collaborators/", {"user": listener_id}).status_code == 204
    assert listener.patch(path, {"title": "Not owner"}, format="json").status_code == 403
    assert listener.get("/api/v1/discovery/playlists/").data["count"] == 1
    track = f"/api/v1/tracks/{first}/"
    ticket = listener.post(track + "playback-ticket/").data["url"]
    response = APIClient().get(ticket, HTTP_RANGE="bytes=0-49")
    assert response.status_code == 206 and len(b"".join(response.streaming_content)) == 50
    attempt = listener.post(track + "playback-sessions/").data
    response = listener.get(
        track + "stream/", {"playback_session": attempt["id"]}, HTTP_RANGE="bytes=0-49"
    )
    assert response.status_code == 206
    list(response.streaming_content)
    time.sleep(0.2)
    accepted = listener.post(
        "/api/v1/playback-sessions/" + attempt["id"] + "/complete/", {"seconds": 0.2}
    )
    assert accepted.status_code == 200 and accepted.data["credited"] is True, accepted.data
    assert listener.get("/api/v1/discovery/tracks/?mode=popular").data["results"][0]["id"] == first
    assert listener.put("/api/v1/users/finalartist/follow/").status_code == 204
    for action in ["like", "repost"]:
        assert listener.put(track + action + "/").status_code == 204
    assert (
        listener.post(
            track + "comments/", {"body": "Integrated comment", "timestamp_ms": 100}
        ).status_code
        == 201
    )
    assert artist.get("/api/v1/notifications/").data["count"] == 4
    assert listener.get("/api/v1/feed/").data["count"] >= 4
    summary = listener.get(track).data["social"]
    assert summary["likes_count"] == summary["reposts_count"] == summary["comments_count"] == 1
    asset = AudioAsset.objects.get(track_id=first)
    old_key = asset.playback_key
    old_bytes = (settings.MEDIA_ROOT / old_key).read_bytes()
    failed = upload(
        artist, first, b"RIFF0000WAVEinvalid", settings, key="bad-replacement", replace=True
    )
    assert failed.data["state"] == "rejected"
    asset.refresh_from_db()
    assert asset.playback_key == old_key and asset.state == "ready"
    response = listener.get(track + "stream/")
    assert b"".join(response.streaming_content) == old_bytes
    assert MediaVersion.objects.filter(track_id=first, state="rejected").exists()


def test_copyright_takedown_independent_appeal_and_account_restore(environment, settings):
    artist, artist_id, old_pair = join("restrictedartist")
    pk, _ = publish(artist, artist_id, environment, settings)
    claimant, _, _ = join("rightsclaimant")
    moderator, staff = staff_client("finalmoderator", environment)
    independent, _ = staff_client("finalreviewer", environment)
    data = {
        "track": pk,
        "key": "formal-complaint",
        "contact_email": "rights@example.test",
        "claimant_name": "Claimant",
        "rights_holder": "Claimant",
        "work": "Synthetic work",
        "description": "Synthetic allegation",
        "signature": "Claimant",
        "declarations": {"authority": True, "good_faith": True},
    }
    response = claimant.post("/api/v1/copyright-complaints/", data, format="json")
    assert response.status_code == 201, response.data
    complaint = response.data["id"]
    case = Case.objects.get(category="copyright")
    for revision, state in [(0, "review"), (1, "accepted")]:
        assert (
            moderator.post(
                f"/api/v1/staff/copyright/{complaint}/decide/",
                {"revision": revision, "state": state, "note": "Reviewed synthetic claim"},
            ).status_code
            == 200
        )
    ticket = artist.post(f"/api/v1/tracks/{pk}/playback-ticket/").data["url"]
    action = moderator.post(
        f"/api/v1/staff/cases/{case.pk}/enforce/",
        {
            "revision": 2,
            "scope": "content",
            "kind": "quarantine",
            "reason": "Reviewed",
            "confirm": True,
        },
    )
    assert action.status_code == 201, action.data
    assert APIClient().get(ticket).status_code == 404
    assert claimant.get("/api/v1/discovery/tracks/").data["count"] == 0
    assert Evidence.objects.filter(case=case).exists()
    appeal = artist.post(
        "/api/v1/appeals/",
        {"content_action": action.data["id"], "reason": "Request independent review"},
    )
    assert appeal.status_code == 201, appeal.data
    assert (
        independent.post(
            f"/api/v1/staff/appeals/{appeal.data['id']}/decide/",
            {"revision": 3, "state": "reversed", "note": "Independent reversal"},
        ).status_code
        == 200
    )
    assert claimant.get("/api/v1/discovery/tracks/").data["count"] == 1
    report = claimant.post(
        "/api/v1/reports/",
        {"account": artist_id, "reason": "abuse", "details": "Synthetic account case"},
    )
    assert report.status_code == 201
    account_case = Case.objects.get(account_id=artist_id)
    suspension = moderator.post(
        f"/api/v1/staff/cases/{account_case.pk}/enforce/",
        {
            "revision": 0,
            "scope": "account",
            "kind": "suspend",
            "reason": "Reviewed account issue",
            "confirm": True,
        },
    )
    assert suspension.status_code == 201, suspension.data
    assert artist.get("/api/v1/me/").status_code in {401, 403}
    assert APIClient().post(
        "/api/v1/auth/login/", {"username": "restrictedartist", "password": PASSWORD}
    ).status_code in {401, 403}
    assert APIClient().post(
        "/api/v1/auth/refresh/", {"refresh": old_pair["refresh"]}
    ).status_code in {401, 403}
    assert APIClient().get(f"/api/v1/tracks/{pk}/stream/").status_code == 404
    review = APIClient()
    restricted = review.post(
        "/api/v1/review-access/", {"username": "restrictedartist", "password": PASSWORD}
    ).data["access"]
    review.credentials(HTTP_AUTHORIZATION="Bearer " + restricted)
    assert review.get("/api/v1/me/restrictions/").status_code == 200
    assert (
        review.post(
            "/api/v1/appeals/",
            {"account_action": suspension.data["id"], "reason": "Review suspension"},
        ).status_code
        == 201
    )
    assert (
        moderator.post(
            f"/api/v1/staff/cases/{account_case.pk}/restore/",
            {
                "revision": 1,
                "scope": "account",
                "action": suspension.data["id"],
                "reason": "Restored",
                "confirm": True,
            },
        ).status_code
        == 200
    )
    assert artist.get("/api/v1/me/").status_code == 401
    assert (
        APIClient()
        .post("/api/v1/auth/login/", {"username": "restrictedartist", "password": PASSWORD})
        .status_code
        == 200
    )
    assert AuditEvent.objects.filter(event="appeal.reviewed").exists()
