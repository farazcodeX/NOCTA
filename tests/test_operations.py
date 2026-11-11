"""Operational boundaries: private enrollment, recovery invalidation, archives and browser contracts."""

import io
import json
import tarfile
import pytest
from django.contrib.auth import get_user_model
from django.contrib.sessions.models import Session
from django.core.management import call_command, CommandError
from django.utils import timezone
from datetime import timedelta
from django_otp.plugins.otp_totp.models import TOTPDevice
from rest_framework.test import APIClient
from apps.accounts.models import AccountChallenge, AuthSession
from apps.accounts.sessions import issue_session
from apps.moderation.models import AuditEvent
from nocta.operations.backup import safe_members, pack_media, create

pytestmark = pytest.mark.django_db


def test_browser_preflight_and_exposed_metadata(settings):
    settings.CORS_ALLOWED_ORIGINS = ["https://player.example.test"]
    c = APIClient()
    response = c.options(
        "/api/v1/tracks/",
        HTTP_ORIGIN="https://player.example.test",
        HTTP_ACCESS_CONTROL_REQUEST_METHOD="POST",
        HTTP_ACCESS_CONTROL_REQUEST_HEADERS="authorization,content-type,idempotency-key",
    )
    assert response.status_code == 200
    assert "idempotency-key" in response["Access-Control-Allow-Headers"]
    assert response["Access-Control-Allow-Origin"] == "https://player.example.test"
    assert "Access-Control-Allow-Credentials" not in response
    response = c.get("/api/v1/health/live/", HTTP_ORIGIN="https://player.example.test")
    for header in ["Content-Range", "Accept-Ranges", "ETag", "X-Request-ID", "Retry-After"]:
        assert header.lower() in response["Access-Control-Expose-Headers"].lower()


def test_offline_enrollment_never_overwrites_or_prints_seed(tmp_path):
    User = get_user_model()
    actor = User.objects.create_superuser(
        username="offline-admin",
        email="offline-admin@example.test",
        password="only-a-synthetic-test",
    )
    staff = User.objects.create_user(
        username="offline-staff", email="offline-staff@example.test", is_staff=True
    )
    output = tmp_path / "enrollment.txt"
    output.write_text("existing-user-file")
    with pytest.raises(FileExistsError):
        call_command(
            "enroll_staff_mfa",
            actor=actor.username,
            target=staff.username,
            output=str(output),
            reason="Verified identity",
            confirm=True,
        )
    assert (
        output.read_text() == "existing-user-file"
        and not TOTPDevice.objects.filter(user=staff).exists()
    )
    output.unlink()
    stream = io.StringIO()
    call_command(
        "enroll_staff_mfa",
        actor=actor.username,
        target=staff.username,
        output=str(output),
        reason="Verified identity",
        confirm=True,
        stdout=stream,
    )
    assert output.stat().st_mode & 0o077 == 0
    assert "otpauth:" not in stream.getvalue()
    assert TOTPDevice.objects.get(user=staff).confirmed is False
    with pytest.raises(CommandError):
        call_command(
            "enroll_staff_mfa",
            actor=actor.username,
            target=staff.username,
            output=str(tmp_path / "another"),
            reason="Attempt replacement",
            confirm=True,
        )


def test_restore_invalidation_preserves_history_but_revokes_all_credential_types():
    User = get_user_model()
    admin = User.objects.create_superuser(
        username="recover-admin",
        email="recover-admin@example.test",
        password="synthetic-recovery-test",
    )
    token = issue_session(admin)
    Session.objects.create(
        session_key="restored-admin-session",
        session_data="synthetic",
        expire_date=timezone.now() + timedelta(days=1),
    )
    challenge = AccountChallenge.objects.create(
        user=admin, digest="a" * 64, purpose="reset", expires_at=timezone.now() + timedelta(hours=1)
    )
    with pytest.raises(CommandError):
        call_command("invalidate_restored_sessions", actor=admin.username)
    assert AuthSession.objects.filter(revoked_at__isnull=True).exists()
    call_command("invalidate_restored_sessions", actor=admin.username, confirm=True)
    admin.refresh_from_db()
    challenge.refresh_from_db()
    assert admin.token_version > token["version"] and challenge.consumed
    assert (
        not Session.objects.exists()
        and not AuthSession.objects.filter(revoked_at__isnull=True).exists()
    )
    assert AuditEvent.objects.filter(event="recovery.sessions_invalidated").exists()


@pytest.mark.parametrize("name", ["../escape", "/absolute"])
def test_restore_rejects_path_traversal(name):
    data = io.BytesIO()
    with tarfile.open(fileobj=data, mode="w") as archive:
        member = tarfile.TarInfo(name)
        member.size = 1
        archive.addfile(member, io.BytesIO(b"x"))
    data.seek(0)
    with tarfile.open(fileobj=data) as archive:
        with pytest.raises(ValueError):
            safe_members(archive)


def test_backup_rejects_symlinks_and_unconfirmed_quiescence(tmp_path):
    media = tmp_path / "media"
    media.mkdir()
    (media / "linked").symlink_to("/etc/passwd")
    with pytest.raises(ValueError):
        pack_media(media, tmp_path / "media.tar")
    with pytest.raises(ValueError):
        create(tmp_path / "backups", media, plaintext_drill=True)
    with pytest.raises(ValueError):
        create(tmp_path / "backups", media, quiesced=True)


def test_operational_snapshot_is_private_aggregate_and_alerts_backup_missing(tmp_path, settings):
    from nocta.operations.metrics import snapshot

    settings.MEDIA_ROOT = tmp_path
    settings.NOCTA_BACKUP_STATUS_FILE = ""
    result = snapshot()
    assert "backup_unverified" in result["alerts"]
    assert result["database"] is True
    assert not {"users", "emails", "tokens", "complainants"} & set(result)
    output = io.StringIO()
    call_command("operations_status", stdout=output)
    assert json.loads(output.getvalue())["database"] is True
    with pytest.raises(CommandError):
        call_command("operations_status", check=True, stdout=io.StringIO())


def test_backup_retention_requires_approval_and_preserves_unrelated_files(tmp_path):
    from nocta.operations.backup import prune_backups, digest

    root = tmp_path / "backups"
    root.mkdir(mode=0o700)
    unrelated = root / "operator-notes"
    unrelated.write_text("Preserve this")
    for day in range(1, 5):
        path = root / f"nocta-backup-2026010{day}T000000Z-aaaaaaaa"
        path.mkdir()
        artifact = path / "backup.cms"
        artifact.write_bytes(b"synthetic-test-artifact")
        (path / "integrity.json").write_text(
            json.dumps({"artifact": "backup.cms", "sha256": digest(artifact)})
        )
    with pytest.raises(ValueError):
        prune_backups(root, 2)
    assert prune_backups(root, 2, confirmed=True) == 2
    assert unrelated.read_text() == "Preserve this"


@pytest.mark.django_db(transaction=True)
def test_concurrent_expiry_appends_once_and_keeps_history():
    from concurrent.futures import ThreadPoolExecutor
    from django.db import close_old_connections
    from apps.moderation.models import Case, AccountEnforcement
    from apps.moderation.services import expire

    User = get_user_model()
    owner = User.objects.create_user(username="expiry-owner", email="expiry-owner@example.test")
    actor = User.objects.create_user(
        username="expiry-actor", email="expiry-actor@example.test", is_staff=True
    )
    case = Case.objects.create(account=owner, category="abuse")
    action = AccountEnforcement.objects.create(
        case=case,
        actor=actor,
        account=owner,
        kind="upload",
        reason="Elapsed restriction",
        expires_at=timezone.now() - timedelta(seconds=1),
    )

    def run(_):
        close_old_connections()
        try:
            return expire()
        finally:
            close_old_connections()

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(run, range(2)))
    assert sorted(results) == [0, 1]
    action.refresh_from_db()
    assert action.ended_at == action.expires_at
    assert AuditEvent.objects.filter(event="action.expired", target=str(action.pk)).count() == 1


@pytest.mark.django_db(transaction=True)
def test_concurrent_expired_job_recovery_has_one_fenced_claim():
    from concurrent.futures import ThreadPoolExecutor
    from django.db import close_old_connections
    from apps.catalog.models import Track
    from apps.audio.models import MediaVersion, ProcessingJob
    from apps.audio.services import claim_job
    import uuid

    owner = get_user_model().objects.create_user(
        username="lease-owner", email="lease-owner@example.test"
    )
    track = Track.objects.create(owner=owner, title="Expired synthetic lease")
    version = MediaVersion.objects.create(
        track=track, original_key="synthetic", original_bytes=1, reserved_bytes=1
    )
    previous = uuid.uuid4()
    job = ProcessingJob.objects.create(
        version=version,
        state="processing",
        attempts=1,
        lease_until=timezone.now() - timedelta(seconds=1),
        lease_token=previous,
    )

    def run(_):
        close_old_connections()
        try:
            result = claim_job()
            return result.pk if result else None
        finally:
            close_old_connections()

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(run, range(2)))
    assert results.count(job.pk) == 1 and results.count(None) == 1
    job.refresh_from_db()
    assert job.lease_token != previous and job.attempts == 2 and job.lease_until > timezone.now()
