"""Real M4 media/PG tests; synthetic FFmpeg fixtures, no copyrighted audio."""

import hashlib
import socket
import subprocess
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from unittest.mock import patch

import pytest
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import close_old_connections, transaction
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.serializers import LoginSerializer
from apps.audio import uploads
from apps.audio.cleanup import cleanup, reconcile
from apps.audio.decoder import run
from apps.audio.models import AudioAsset, MediaVersion, ProcessingJob, StorageGarbage, UploadSession
from apps.audio.services import activate, claim_job, process_one
from apps.audio.storage import storage
from apps.catalog.models import Track
from tests.test_audio import make_file

pytestmark = pytest.mark.django_db
BASE = "/api/v1/"
User = get_user_model()


@pytest.fixture(autouse=True)
def isolated_media(tmp_path, settings):
    settings.MEDIA_ROOT = tmp_path / "private"
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def owner():
    return User.objects.create_user(
        username="pipeline", email="pipeline@example.com", verified=True
    )


def client(user=None, real=False):
    c = APIClient()
    if user:
        if real:
            c.credentials(
                HTTP_AUTHORIZATION="Bearer " + str(LoginSerializer.get_token(user).access_token)
            )
        else:
            c.force_authenticate(user)
    return c


def track(user):
    return Track.objects.create(owner=user, title="Synthetic test audio")


def initiate(c, t, data, replace=False, key=None):
    headers = {"HTTP_IDEMPOTENCY_KEY": key} if key else {}
    return c.post(
        BASE + f"tracks/{t.pk}/uploads/",
        {
            "expected_bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest(),
            "replace": replace,
        },
        format="json",
        **headers,
    )


def staged(c, t, data, replace=False):
    response = initiate(c, t, data, replace)
    assert response.status_code == 201, response.data
    pk = response.data["id"]
    assert (
        c.put(
            BASE + f"uploads/{pk}/content/",
            {"file": SimpleUploadedFile("../../untrusted.wav", data)},
            format="multipart",
        ).status_code
        == 200
    )
    response = c.post(BASE + f"uploads/{pk}/complete/")
    assert response.status_code == 202, response.data
    return UploadSession.objects.get(pk=pk)


@pytest.mark.parametrize("extension", ["mp3", "wav", "flac", "aac", "m4a", "ogg", "opus"])
def test_explicit_sessions_validate_real_formats_and_charge_actual_bytes(
    owner, tmp_path, extension
):
    data = make_file(tmp_path, extension).read()
    t = track(owner)
    c = client(owner)
    session = staged(c, t, data)
    assert session.state == "queued" and session.version.duration is None
    assert AudioAsset.objects.get(track=t).state == "queued"
    assert process_one()
    session.refresh_from_db()
    version = MediaVersion.objects.get(pk=session.version_id)
    asset = AudioAsset.objects.get(track=t)
    owner.refresh_from_db()
    t.refresh_from_db()
    assert version.state == session.state == asset.state == "ready"
    assert asset.active_version_id == version.pk and t.status == "draft" and t.published_at is None
    assert (
        0 < version.channels <= 8
        and version.bitrate > 0
        and version.playback_metadata["codec"] == "mp3"
    )
    assert version.sha256 == hashlib.sha256(data).hexdigest()
    assert storage().checksum(version.original_key) == version.sha256
    assert storage().checksum(version.playback_key) == version.playback_sha256
    assert len(version.waveform) <= 1000 and all(0 <= value <= 1 for value in version.waveform)
    assert owner.used_bytes == version.reserved_bytes and owner.used_bytes < len(data) + 1048576
    if extension == "mp3":
        assert version.profile == "mp3-v1-copied"
    else:
        assert version.profile == "mp3-v1-encoded"
    assert client().get(BASE + f"tracks/{t.pk}/stream/").status_code == 404
    assert c.post(BASE + f"tracks/{t.pk}/publication/", {"status": "published"}).status_code == 200


def test_ownership_status_checksum_and_private_path_contract(owner, tmp_path):
    t = track(owner)
    data = make_file(tmp_path, "wav").read()
    c = client(owner)
    other = User.objects.create_user(username="outsider", email="other@example.com", verified=True)
    assert initiate(client(), t, data).status_code == 401
    assert initiate(client(other), t, data).status_code == 404
    response = initiate(c, t, data)
    pk = response.data["id"]
    assert "staging_key" not in response.data and "original_key" not in str(response.data)
    for action in ("", "content/", "complete/", "retry/"):
        target = BASE + f"uploads/{pk}/" + action
        response = client(other).get(target) if not action else client(other).post(target)
        assert response.status_code in {404, 405}
    assert client(other).delete(BASE + f"uploads/{pk}/").status_code == 404
    assert c.post(BASE + f"uploads/{pk}/complete/").status_code == 409
    bad = bytearray(data)
    bad[-1] ^= 1
    assert (
        c.put(
            BASE + f"uploads/{pk}/content/",
            {"file": SimpleUploadedFile("tone.wav", bytes(bad))},
            format="multipart",
        ).status_code
        == 400
    )
    owner.refresh_from_db()
    assert owner.used_bytes == 0 and not AudioAsset.objects.exists()


@pytest.mark.parametrize("run_decoder", [False, True], ids=["database", "real_decoder"])
def test_idempotent_initiation_completion_and_single_job(owner, tmp_path, run_decoder):
    t = track(owner)
    data = make_file(tmp_path, "wav").read()
    c = client(owner)
    a = initiate(c, t, data, key="one-logical-upload")
    b = initiate(c, t, data, key="one-logical-upload")
    assert a.data["id"] == b.data["id"] and UploadSession.objects.count() == 1
    other_track = track(owner)
    assert initiate(c, other_track, data, key="one-logical-upload").status_code == 409
    pk = a.data["id"]
    assert (
        c.put(
            BASE + f"uploads/{pk}/content/",
            {"file": SimpleUploadedFile("tone.wav", data)},
            format="multipart",
        ).status_code
        == 200
    )
    assert (
        c.put(
            BASE + f"uploads/{pk}/content/",
            {"file": SimpleUploadedFile("tone.wav", data)},
            format="multipart",
        ).status_code
        == 409
    )
    first = c.post(BASE + f"uploads/{pk}/complete/")
    second = c.post(BASE + f"uploads/{pk}/complete/")
    assert first.status_code == second.status_code == 202
    assert first.data["version"]["id"] == second.data["version"]["id"]
    assert ProcessingJob.objects.count() == MediaVersion.objects.count() == 1
    assert ProcessingJob.objects.get().state == "queued"
    if run_decoder:
        assert process_one() and not process_one()


@pytest.mark.parametrize(
    "data", [b"garbage", b"\x89PNG\r\n\x1a\n" + b"not audio", b"", b"RIFF0000WAVE" + b"corrupt"]
)
def test_signature_or_decoder_rejects_invalid_media(owner, data):
    t = track(owner)
    c = client(owner)
    if not data:
        assert initiate(c, t, data).status_code == 400
        return
    response = initiate(c, t, data)
    pk = response.data["id"]
    response = c.put(
        BASE + f"uploads/{pk}/content/",
        {"file": SimpleUploadedFile("renamed.mp3", data)},
        format="multipart",
    )
    if response.status_code == 200:
        assert c.post(BASE + f"uploads/{pk}/complete/").status_code == 202
        assert process_one()
        assert UploadSession.objects.get(pk=pk).state == "rejected"
        assert c.post(BASE + f"uploads/{pk}/retry/").status_code == 409
    else:
        assert response.status_code == 400
    owner.refresh_from_db()
    assert owner.used_bytes == 0
    assert not AudioAsset.objects.filter(state="ready").exists()


def test_corrupt_and_truncated_audio_are_never_ready(owner, tmp_path):
    data = make_file(tmp_path, "wav").read()
    c = client(owner)
    session = staged(c, track(owner), data[: len(data) // 2])
    assert process_one()
    session.refresh_from_db()
    assert session.state == "rejected"
    owner.refresh_from_db()
    assert owner.used_bytes == 0


def test_cancel_expire_and_interrupted_copy_release_reservations(owner, tmp_path):
    data = make_file(tmp_path, "wav").read()
    c = client(owner)
    t = track(owner)
    pk = initiate(c, t, data).data["id"]
    owner.refresh_from_db()
    assert owner.used_bytes > len(data)
    assert c.delete(BASE + f"uploads/{pk}/").status_code == 204
    assert c.delete(BASE + f"uploads/{pk}/").status_code == 204
    assert c.post(BASE + f"uploads/{pk}/complete/").status_code == 409
    owner.refresh_from_db()
    assert owner.used_bytes == 0
    session = uploads.initiate(owner, t.pk, len(data))

    class Interrupted:
        def chunks(self):
            yield data[:32]
            raise OSError("client interrupted")

    with pytest.raises(OSError):
        uploads.receive(owner, session.pk, Interrupted())
    owner.refresh_from_db()
    assert owner.used_bytes == 0
    session = uploads.initiate(owner, t.pk, len(data))
    UploadSession.objects.filter(pk=session.pk).update(
        expires_at=timezone.now() - timedelta(seconds=1)
    )
    preview = cleanup(dry_run=True)
    assert preview["uploads"] == 1
    owner.refresh_from_db()
    assert owner.used_bytes > 0
    cleanup()
    owner.refresh_from_db()
    assert owner.used_bytes == 0
    assert UploadSession.objects.get(pk=session.pk).state == "expired"


@pytest.mark.parametrize("action", ["complete", "cancel", "expire", "delete", "delete_with_asset"])
def test_upload_finalization_rollback_keeps_retry_and_cleanup_consistent(owner, tmp_path, action):
    c = client(owner)
    t = track(owner)
    data = make_file(tmp_path, "wav").read()
    if action == "delete_with_asset":
        # A previous failed upload supplies an asset but no active rendition.
        AudioAsset.objects.create(track=t, state="failed", original_bytes=0, reserved_bytes=0)
    pk = initiate(c, t, data, replace=action == "delete_with_asset").data["id"]
    url = BASE + f"uploads/{pk}/"
    assert (
        c.put(
            url + "content/",
            {"file": SimpleUploadedFile("tone.wav", data)},
            format="multipart",
        ).status_code
        == 200
    )
    with transaction.atomic():
        assert c.post(url + "complete/").status_code == 202
        transaction.set_rollback(True)
    session = UploadSession.objects.get(pk=pk)
    original_key = f"originals/{pk}"
    store = storage()
    assert session.state == "uploaded" and session.version_id is None
    assert not ProcessingJob.objects.exists()
    assert store.checksum(original_key) == hashlib.sha256(data).hexdigest()
    assert not store.path(session.staging_key).exists()

    if action == "complete":
        first = c.post(url + "complete/")
        second = c.post(url + "complete/")
        assert first.status_code == second.status_code == 202
        assert first.data["version"]["id"] == second.data["version"]["id"]
        assert ProcessingJob.objects.get().state == "queued"
        assert not StorageGarbage.objects.filter(key=original_key).exists()
        assert store.path(original_key).is_file()
        return

    if action == "cancel":
        assert c.delete(url).status_code == 204
        assert c.delete(url).status_code == 204
    elif action == "expire":
        UploadSession.objects.filter(pk=pk).update(expires_at=timezone.now() - timedelta(seconds=1))
        assert cleanup()["uploads"] == 1
        assert not store.path(original_key).exists()
    else:
        assert c.delete(BASE + f"tracks/{t.pk}/").status_code == 204

    if action != "expire":
        assert StorageGarbage.objects.filter(key=original_key).exists()
        cleanup()
    owner.refresh_from_db()
    session.refresh_from_db()
    assert owner.used_bytes == session.reserved_bytes == 0
    assert session.state == ("expired" if action == "expire" else "cancelled")
    assert not store.path(original_key).exists()
    assert not ProcessingJob.objects.exists()
    assert cleanup()["files"] == 0


def test_declared_size_is_not_trusted_and_upload_limits_are_configurable(owner, tmp_path, settings):
    data = make_file(tmp_path, "wav").read()
    t = track(owner)
    c = client(owner)
    settings.MAX_AUDIO_BYTES = 5
    assert initiate(c, t, data).status_code == 400
    settings.MAX_AUDIO_BYTES = len(data) + 1
    session = uploads.initiate(owner, t.pk, 1)
    with pytest.raises(ValueError):
        uploads.receive(owner, session.pk, SimpleUploadedFile("tone.wav", data))
    owner.refresh_from_db()
    assert owner.used_bytes == 0
    settings.NOCTA_MAX_UPLOADS = 1
    uploads.initiate(owner, t.pk, len(data))
    assert initiate(c, track(owner), data).status_code == 400


def test_storage_rejects_traversal_symlinks_and_never_uses_filename(owner, tmp_path):
    store = storage()
    secret = tmp_path / "secret"
    secret.write_bytes(b"private")
    (store.root / "originals/link").symlink_to(secret)
    for key in (
        "../secret",
        "/etc/passwd",
        "originals/link",
        "originals/../../secret",
        "originals\\secret",
    ):
        with pytest.raises((ValueError, OSError)):
            store.open(key)
    data = make_file(tmp_path, "wav").read()
    session = uploads.initiate(owner, track(owner).pk, len(data))
    uploads.receive(owner, session.pk, SimpleUploadedFile("../../private.wav", data))
    session.refresh_from_db()
    assert session.staging_key == "staging/" + str(session.pk)
    assert "private.wav" not in session.staging_key
    assert store.path(session.staging_key).stat().st_mode & 0o777 == 0o600


def test_decoder_cannot_read_application_files_or_host_network(tmp_path):
    work = tmp_path / "output"
    work.mkdir()
    source = tmp_path / "source"
    source.write_bytes(b"input")
    secret = tmp_path / "secret"
    secret.write_bytes(b"should-not-be-visible")
    listener = socket.socket()
    listener.bind(("127.0.0.1", 0))
    listener.listen()
    port = listener.getsockname()[1]
    try:
        code = f"import os,socket;assert not os.path.exists({str(secret)!r});assert 'DJANGO_SECRET_KEY' not in os.environ; s=socket.socket();s.settimeout(.1); assert s.connect_ex(('127.0.0.1',{port}))!=0;print('isolated')"
        result = run("python3", ["-c", code], source, work, timeout=10)
        # The explicit work mount intentionally exposes only the workspace. Put
        # application-like secret outside it for the actual isolation assertion.
        assert result.stdout.strip() == b"isolated"
    finally:
        listener.close()


def test_replacement_activation_and_failed_replacement_preserve_playback(owner, tmp_path):
    data = make_file(tmp_path, "wav").read()
    t = track(owner)
    c = client(owner)
    staged(c, t, data)
    assert process_one()
    old = AudioAsset.objects.get(track=t)
    old_key = old.playback_key
    old_version = old.active_version_id
    assert (
        c.patch(
            BASE + f"tracks/{t.pk}/", {"status": "published", "visibility": "public"}
        ).status_code
        == 200
    )
    replacement = staged(c, t, b"RIFF0000WAVEcorrupt", replace=True)
    assert AudioAsset.objects.get(track=t).active_version_id == old_version
    assert process_one()
    replacement.refresh_from_db()
    assert replacement.state == "rejected"
    current = AudioAsset.objects.get(track=t)
    assert current.state == "ready" and current.playback_key == old_key
    assert client().get(BASE + f"tracks/{t.pk}/stream/").status_code == 200
    successful = staged(c, t, data, replace=True)
    assert process_one()
    current.refresh_from_db()
    owner.refresh_from_db()
    assert current.active_version_id == successful.version_id and current.playback_key != old_key
    assert storage().path(old_key).is_file()  # Retained and charged, not destroyed.
    assert reconcile()["mismatched"] == 0
    MediaVersion.objects.filter(pk=old_version).update(
        updated_at=timezone.now() - timedelta(days=2)
    )
    before = owner.used_bytes
    assert cleanup(dry_run=True)["versions"] == 1
    assert storage().path(old_key).exists()
    cleanup()
    owner.refresh_from_db()
    assert not storage().path(old_key).exists() and owner.used_bytes < before
    assert storage().path(current.playback_key).exists() and reconcile()["mismatched"] == 0


def test_transient_timeout_retries_keep_original_and_allow_bounded_manual_retry(owner, tmp_path):
    data = make_file(tmp_path, "wav").read()
    c = client(owner)
    t = track(owner)
    session = staged(c, t, data)
    with patch(
        "apps.audio.decoder.subprocess.run", side_effect=subprocess.TimeoutExpired("ffprobe", 20)
    ):
        for _ in range(3):
            assert process_one()
    session.refresh_from_db()
    version = MediaVersion.objects.get(pk=session.version_id)
    assert session.state == "failed" and version.reserved_bytes == len(data)
    assert storage().path(version.original_key).is_file()
    assert c.post(BASE + f"uploads/{session.pk}/retry/").status_code == 202
    assert process_one()
    session.refresh_from_db()
    assert session.state == "ready"
    assert c.post(BASE + f"uploads/{session.pk}/retry/").status_code == 409


def test_stale_job_cannot_activate_after_new_lease_or_cancellation(owner, tmp_path):
    data = make_file(tmp_path, "wav").read()
    session = staged(client(owner), track(owner), data)
    first = claim_job()
    ProcessingJob.objects.filter(pk=first.pk).update(
        lease_until=timezone.now() - timedelta(seconds=1)
    )
    second = claim_job()
    assert second.lease_token != first.lease_token
    assert not activate(first, {}, "playback/stale", [], 1, "", "encoded", {})
    uploads.cancel(owner, session.pk)
    assert not activate(second, {}, "playback/stale", [], 1, "", "encoded", {})
    assert not AudioAsset.objects.filter(state="ready").exists()
    assert reconcile()["mismatched"] == 0


def test_original_tampering_is_rejected_by_checksum(owner, tmp_path):
    session = staged(client(owner), track(owner), make_file(tmp_path, "wav").read())
    storage().path(session.version.original_key).write_bytes(b"tampered")
    assert process_one()
    session.refresh_from_db()
    assert session.state == "rejected"


def test_pending_jobs_limit_retry_limits_and_accounting_repair(owner, tmp_path, settings):
    data = make_file(tmp_path, "wav").read()
    settings.NOCTA_MAX_PENDING_JOBS = 1
    staged(client(owner), track(owner), data)
    assert initiate(client(owner), track(owner), data).status_code == 400
    User.objects.filter(pk=owner.pk).update(used_bytes=0)
    assert reconcile()["mismatched"] == 1
    assert reconcile(repair=True)["mismatched"] == 1
    assert reconcile()["mismatched"] == 0


def test_cleanup_protects_referenced_files_and_dry_run_does_not_create_storage(
    owner, tmp_path, settings
):
    cleanup(dry_run=True)
    assert not settings.MEDIA_ROOT.exists()
    session = staged(client(owner), track(owner), make_file(tmp_path, "wav").read())
    assert process_one()
    asset = AudioAsset.objects.get(track=session.track)
    StorageGarbage.objects.create(key=asset.playback_key)
    assert cleanup()["protected"] == 1 and storage().path(asset.playback_key).exists()
    assert reconcile()["mismatched"] == 0


def test_session_bound_tickets_revoke_immediately_and_reject_cross_session(owner, tmp_path):
    session = staged(client(owner), track(owner), make_file(tmp_path, "wav").read())
    assert process_one()
    t = session.track
    a, b = client(owner, real=True), client(owner, real=True)
    url = BASE + f"tracks/{t.pk}/"
    ticket = a.post(url + "playback-ticket/")
    assert ticket.status_code == 200
    ticket_url = ticket.data["url"]
    assert client().get(ticket_url).status_code == 200  # Bearer capability in its own session.
    assert b.get(ticket_url).status_code == 401
    assert a.post(BASE + "auth/logout-current/").status_code == 204
    assert client().get(ticket_url).status_code == 401
    assert b.get(url + "stream/").status_code == 200
    assert client().get(url + "waveform/").status_code == 404


def test_waveform_resolution_is_configurable_and_private(owner, tmp_path, settings):
    settings.NOCTA_WAVEFORM_PEAKS = 64
    t = track(owner)
    staged(client(owner), t, make_file(tmp_path, "wav").read())
    assert process_one()
    response = client(owner).get(BASE + f"tracks/{t.pk}/waveform/")
    assert response.status_code == 200 and 0 < len(response.data["peaks"]) <= 64
    assert response["Cache-Control"] == "private, no-store"
    other = User.objects.create_user(username="listener", email="listener@example.com")
    assert client(other).get(BASE + f"tracks/{t.pk}/waveform/").status_code == 404


@pytest.mark.django_db(transaction=True)
def test_concurrent_upload_initiation_cannot_overbook_quota(owner):
    User.objects.filter(pk=owner.pk).update(quota_bytes=1100000)
    tracks = [track(owner), track(owner)]

    def start(pk):
        close_old_connections()
        try:
            response = client(User.objects.get(pk=owner.pk)).post(
                BASE + f"tracks/{pk}/uploads/", {"expected_bytes": 10000}
            )
            return response.status_code
        finally:
            close_old_connections()

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(start, [t.pk for t in tracks])) == [201, 400]
    owner.refresh_from_db()
    assert owner.used_bytes <= owner.quota_bytes
    assert UploadSession.objects.count() == 1 and reconcile()["mismatched"] == 0


def test_superseded_failed_candidate_cannot_retry(owner, tmp_path):
    data = make_file(tmp_path, "wav").read()
    t = track(owner)
    first = staged(client(owner), t, data)
    with patch("apps.audio.services.inspect", side_effect=OSError):
        for _ in range(3):
            assert process_one()
    newer = staged(client(owner), t, data, replace=True)
    assert process_one()
    assert AudioAsset.objects.get(track=t).active_version_id == newer.version_id
    assert client(owner).post(BASE + f"uploads/{first.pk}/retry/").status_code == 409
    # A retry accepted by the previous release may already be in the queue.
    ProcessingJob.objects.filter(version_id=first.version_id).update(state="queued", attempts=0)
    assert process_one()
    assert ProcessingJob.objects.get(version_id=first.version_id).error == "superseded"
    assert AudioAsset.objects.get(track=t).active_version_id == newer.version_id


@pytest.mark.django_db(transaction=True)
def test_concurrent_claims_fence_one_attempt(owner, tmp_path):
    from threading import Barrier

    session = staged(client(owner), track(owner), make_file(tmp_path, "wav").read())
    start = Barrier(2)

    def claim():
        try:
            start.wait(timeout=10)
            claimed = claim_job()
            return claimed.pk if claimed else None
        finally:
            close_old_connections()

    with ThreadPoolExecutor(max_workers=2) as pool:
        claims = [pool.submit(claim) for _ in range(2)]
        results = [future.result() for future in claims]
    job = ProcessingJob.objects.get(version=session.version)
    assert results.count(job.pk) == results.count(None) == 1
    assert job.attempts == 1


def test_decoder_runtime_limits_and_timeout(tmp_path, settings):
    source = tmp_path / "original"
    source.write_bytes(b"fixture")
    work = tmp_path / "work"
    work.mkdir()
    result = run(
        "prlimit",
        [
            "--raw",
            "--noheadings",
            "--output",
            "RESOURCE,SOFT",
            "--as",
            "--cpu",
            "--fsize",
            "--nofile",
        ],
        source,
        work,
        timeout=10,
    )
    limits = dict(line.split() for line in result.stdout.decode().splitlines())
    assert {name: int(value) for name, value in limits.items()} == {
        "AS": settings.NOCTA_MEDIA_MEMORY,
        "CPU": 600,
        "FSIZE": settings.NOCTA_MEDIA_SCRATCH,
        "NOFILE": 64,
    }
    import time

    with pytest.raises(subprocess.TimeoutExpired):
        run("sh", ["-c", "sleep 1; touch /work/output/survived"], source, work, timeout=0.25)
    time.sleep(1.1)  # A surviving namespace would have written the marker by now.
    assert not list(work.iterdir())


def test_decoder_rejects_oversized_probe_response(tmp_path):
    from apps.audio.decoder import InvalidMedia

    source = tmp_path / "original"
    source.touch()
    work = tmp_path / "work"
    work.mkdir()
    with pytest.raises(InvalidMedia):
        run("python3", ["-c", "print('a' * 65536)"], source, work, timeout=10)
    assert not list(work.iterdir())


def test_resource_termination_retains_source_and_cleans_attempt(owner, tmp_path):
    t = track(owner)
    session = staged(client(owner), t, make_file(tmp_path, "wav").read())
    with patch(
        "apps.audio.services.run",
        side_effect=subprocess.CalledProcessError(137, "ffmpeg", stderr=b""),
    ):
        for _ in range(3):
            assert process_one()
    session.refresh_from_db()
    assert session.state == "failed" and session.error == "decoder_terminated"
    assert storage().path(session.version.original_key).is_file()
    assert not AudioAsset.objects.get(track=t).active_version_id
    assert not list((storage().root / "work").iterdir())
    assert not list((storage().root / "playback").iterdir())


@pytest.mark.parametrize(
    "field,value",
    [
        ("duration", "3601"),
        ("duration", "nan"),
        ("sample_rate", "7999"),
        ("channels", 9),
        ("codec_name", "unsupported"),
        ("bit_rate", float("inf")),
        ("disposition", "invalid"),
        ("streams", [None]),
        ("streams", [{"codec_type": "audio", "codec_name": "mp3"}] * 2),
    ],
)
def test_invalid_probe_fields_fail_closed(tmp_path, field, value):
    import json
    from apps.audio.decoder import InvalidMedia, inspect

    audio = {"codec_type": "audio", "codec_name": "mp3", "sample_rate": "44100", "channels": 2}
    report = {
        "format": {"duration": "3", "bit_rate": "128000", "format_name": "mp3"},
        "streams": [audio],
    }
    if field == "streams":
        report[field] = value
    elif field == "duration":
        report["format"][field] = value
    else:
        audio[field] = value
    response = subprocess.CompletedProcess([], 0, stdout=json.dumps(report).encode())
    with patch("apps.audio.decoder.run", return_value=response), pytest.raises(InvalidMedia):
        inspect(tmp_path / "input", tmp_path)


def test_worker_rejects_nonregular_output_before_reprobing_or_publishing(
    owner, tmp_path, monkeypatch
):
    from apps.audio import services

    session = staged(client(owner), track(owner), make_file(tmp_path, "wav").read())
    benign = tmp_path / "fixture"
    benign.write_bytes(b"fixture")
    probes = []

    def inspect_source(source, work):
        probes.append(source)
        return {"codec": "pcm_s16le", "duration": 1}

    def produce_link(binary, arguments, source, work, *, timeout):
        (work / "playback.mp3").symlink_to(benign)

    monkeypatch.setattr(services, "inspect", inspect_source)
    monkeypatch.setattr(services, "run", produce_link)
    assert process_one()

    session.refresh_from_db()
    assert session.state == "rejected" and session.error == "invalid_media"
    assert len(probes) == 1
    assert not AudioAsset.objects.get(track=session.track).active_version_id
    assert not list((storage().root / "work").iterdir())
    assert not list((storage().root / "playback").iterdir())
    assert benign.read_bytes() == b"fixture"


def test_decoder_stages_cannot_replace_the_rendition_through_output_mount(
    owner, tmp_path, monkeypatch
):
    from apps.audio import services

    session = staged(client(owner), track(owner), make_file(tmp_path, "wav").read())
    rendition = b"fixture-rendered-by-the-encoder"
    destinations = []

    def inspect_source(source, work):
        destinations.append(work)
        assert not list(work.iterdir())
        if source.name == "playback.mp3":
            assert source.read_bytes() == rendition
            (work / "playback.mp3").write_bytes(b"fixture-from-probe")
            return {"codec": "mp3", "duration": 1}
        return {"codec": "pcm_s16le", "duration": 1, "sample_rate": 44100}

    def transcode(binary, arguments, source, work, *, timeout):
        destinations.append(work)
        assert not list(work.iterdir())
        if source.name == "playback.mp3":
            assert source.read_bytes() == rendition
            assert arguments[arguments.index("-i") - 2 : arguments.index("-i")] == ["-f", "mp3"]
            (work / "playback.mp3").write_bytes(b"fixture-from-waveform-decoder")
            (work / "peaks.pcm").write_bytes(b"\x00\x00" * 8000)
        else:
            (work / "playback.mp3").write_bytes(rendition)

    monkeypatch.setattr(services, "inspect", inspect_source)
    monkeypatch.setattr(services, "run", transcode)
    assert process_one()

    assert len(set(destinations)) == 4
    session.refresh_from_db()
    assert session.state == "ready"
    asset = AudioAsset.objects.get(track=session.track)
    with storage().open(asset.playback_key) as published:
        assert published.read() == rendition
    assert not list((storage().root / "work").iterdir())


def test_worker_records_failure_when_rendition_cleanup_is_unavailable(owner, tmp_path, monkeypatch):
    from apps.audio.storage import LocalPrivateStorage

    session = staged(client(owner), track(owner), make_file(tmp_path, "wav").read())
    version = session.version
    # Change the checksum without invoking a decoder.
    MediaVersion.objects.filter(pk=version.pk).update(sha256="0" * 64)
    delete = LocalPrivateStorage.delete

    def refuse_rendition_cleanup(store, key):
        if key.startswith("playback/"):
            raise OSError("Temporary storage failure")
        return delete(store, key)

    monkeypatch.setattr(LocalPrivateStorage, "delete", refuse_rendition_cleanup)
    assert process_one()
    session.refresh_from_db()
    owner.refresh_from_db()
    version.refresh_from_db()
    job = ProcessingJob.objects.get(version=version)
    assert session.state == version.state == "rejected"
    assert job.state == "failed" and job.lease_until is None and job.error == "invalid_media"
    assert owner.used_bytes == version.reserved_bytes == 0
    rendition = f"playback/{version.pk}-{job.lease_token}.mp3"
    assert set(StorageGarbage.objects.values_list("key", flat=True)) == {
        version.original_key,
        rendition,
    }
    assert cleanup()["files"] == 2
    assert list(StorageGarbage.objects.values_list("key", flat=True)) == [rendition]
    monkeypatch.setattr(LocalPrivateStorage, "delete", delete)
    assert cleanup()["files"] == 1
    assert cleanup()["files"] == 0


def test_cleanup_rechecks_retention_after_version_changes(owner, tmp_path, monkeypatch):
    from apps.audio import cleanup as maintenance
    from apps.audio.services import fail

    session = staged(client(owner), track(owner), make_file(tmp_path, "wav").read())
    fail(claim_job(), terminal=True)
    version = session.version
    past = timezone.now() - timedelta(days=365)
    MediaVersion.objects.filter(pk=version.pk).update(updated_at=past)
    owner.refresh_from_db()
    charged = owner.used_bytes
    retire = maintenance.retire

    def refreshed_since_scan(*args, **kwargs):
        MediaVersion.objects.filter(pk=version.pk).update(updated_at=timezone.now())
        return retire(*args, **kwargs)

    monkeypatch.setattr(maintenance, "retire", refreshed_since_scan)
    assert cleanup()["versions"] == 0
    session.refresh_from_db()
    owner.refresh_from_db()
    version.refresh_from_db()
    assert session.state == version.state == "failed"
    assert owner.used_bytes == charged > 0
    assert storage().path(version.original_key).is_file()
    assert not StorageGarbage.objects.exists()

    monkeypatch.setattr(maintenance, "retire", retire)
    MediaVersion.objects.filter(pk=version.pk).update(updated_at=past)
    assert cleanup()["versions"] == 1
    assert cleanup()["versions"] == 0
    owner.refresh_from_db()
    assert owner.used_bytes == 0
