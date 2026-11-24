import io
import json
import signal
import subprocess
import sys
from datetime import timedelta
from pathlib import Path

import pytest
from django.core import mail
from django.core.cache import cache
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import connection
from django.db.migrations.recorder import MigrationRecorder
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts import email_runtime
from apps.accounts.email_delivery import State, challenge_token, process_one
from apps.accounts.management.commands import process_email
from apps.accounts.models import AccountEmailDelivery, User
from apps.accounts.services import issue_challenge
from scripts import coordinated_backup


@pytest.mark.django_db
def test_release_gate_checks_actual_postgresql_migration_and_role_grants(settings, monkeypatch):
    assert connection.vendor == "postgresql"
    settings.EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
    settings.EMAIL_USE_TLS = True
    settings.CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.db.DatabaseCache",
            "LOCATION": "m14_email_cache",
        }
    }
    for name in ("EMAIL_HOST", "EMAIL_HOST_USER", "EMAIL_HOST_PASSWORD", "DEFAULT_FROM_EMAIL"):
        monkeypatch.setenv(name, "synthetic")
    call_command("createcachetable", "m14_email_cache")
    recorder = MigrationRecorder(connection)
    with connection.cursor() as cursor:
        cursor.execute("CREATE ROLE m14_email_runtime NOLOGIN")
        cursor.execute("GRANT USAGE ON SCHEMA public TO m14_email_runtime")
        cursor.execute("GRANT SELECT ON ALL TABLES IN SCHEMA public TO m14_email_runtime")
        cursor.execute("GRANT UPDATE ON accounts_accountchallenge TO m14_email_runtime")
        cursor.execute("GRANT INSERT, UPDATE, DELETE ON m14_email_cache TO m14_email_runtime")
        cursor.execute("SET ROLE m14_email_runtime")
        try:
            with pytest.raises(ValueError, match="runtime grants"):
                email_runtime.check_release()
        finally:
            cursor.execute("RESET ROLE")

        cursor.execute("GRANT UPDATE ON accounts_accountemaildelivery TO m14_email_runtime")
        recorder.record_unapplied("accounts", email_runtime.RELEASE_MIGRATION)
        cursor.execute("SET ROLE m14_email_runtime")
        try:
            with pytest.raises(ValueError, match="migration"):
                email_runtime.check_release()
        finally:
            cursor.execute("RESET ROLE")
        recorder.record_applied("accounts", email_runtime.RELEASE_MIGRATION)
        cursor.execute("SET ROLE m14_email_runtime")
        try:
            email_runtime.check_release()
        finally:
            cursor.execute("RESET ROLE")
    with pytest.raises(ValueError, match="Runtime role"):
        email_runtime.check_release()

    settings.EMAIL_USE_TLS = False
    with pytest.raises(ValueError, match="TLS"):
        email_runtime.check_release()


def test_worker_checks_release_before_processing_and_finishes_current_cycle_on_sigterm(monkeypatch):
    calls = []

    def fail():
        raise ValueError("sensitive provider detail")

    monkeypatch.setattr(process_email, "check_release", fail)
    monkeypatch.setattr(process_email, "process_one", lambda: calls.append("process"))
    with pytest.raises(CommandError, match="startup blocked") as error:
        call_command("process_email", require_release=True)
    assert "sensitive" not in str(error.value)
    assert calls == []

    def inflight():
        calls.append("process")
        signal.raise_signal(signal.SIGTERM)
        calls.append("finished")
        return True

    monkeypatch.setattr(process_email, "check_release", lambda: calls.append("preflight"))
    monkeypatch.setattr(process_email, "process_one", inflight)
    monkeypatch.setattr(process_email, "record_heartbeat", lambda: calls.append("heartbeat"))
    monkeypatch.setattr(process_email, "close_old_connections", lambda: None)
    original = signal.getsignal(signal.SIGTERM)
    call_command("process_email", require_release=True)
    assert calls == ["preflight", "process", "finished", "heartbeat"]
    assert signal.getsignal(signal.SIGTERM) == original


@pytest.mark.django_db(transaction=True)
def test_restored_verify_and_reset_are_cancelled_without_handoff():
    admin = User.objects.create_superuser(username="operator", email="operator@example.invalid")
    user = User.objects.create_user(username="listener", email="listener@example.invalid")
    for purpose in ("verify", "reset"):
        assert issue_challenge(user, purpose)
    assert issue_challenge(user, "verify")
    terminal = AccountEmailDelivery.objects.get(
        challenge__purpose="verify", challenge__consumed=True
    )
    AccountEmailDelivery.objects.update(attempts=2, retries=1)
    AccountEmailDelivery.objects.filter(pk=terminal.pk).update(
        state=State.UNCERTAIN, last_failure="handoff_unknown", last_failure_at=timezone.now()
    )
    call_command(
        "invalidate_restored_sessions", actor=admin.username, confirm=True, stdout=io.StringIO()
    )
    assert process_one() and process_one()
    terminal.refresh_from_db()
    assert (terminal.state, terminal.attempts, terminal.retries) == (State.UNCERTAIN, 2, 1)
    assert not process_one()
    rows = AccountEmailDelivery.objects.exclude(pk=terminal.pk).select_related("challenge")
    assert {row.state for row in rows} == {State.CANCELLED}
    assert {(row.attempts, row.retries) for row in rows} == {(3, 1)}
    assert all(row.challenge.consumed for row in rows)
    assert not mail.outbox


@pytest.mark.django_db
def test_private_monitoring_distinguishes_live_process_from_stalled_queue(
    tmp_path, settings, caplog, monkeypatch
):
    settings.MEDIA_ROOT = tmp_path
    cache.delete(email_runtime.HEARTBEAT)
    user = User.objects.create_user(username="operator", email="private-listener@example.invalid")
    assert issue_challenge(user, "verify")
    assert issue_challenge(user, "reset")
    rows = AccountEmailDelivery.objects.select_related("challenge")
    due = rows.get(challenge__purpose="verify")
    token = challenge_token(due.challenge)
    now = timezone.now()
    rows.filter(pk=due.pk).update(available_at=now - timedelta(seconds=150))
    rows.exclude(pk=due.pk).update(
        state=State.UNCERTAIN, last_failure="handoff_unknown", last_failure_at=now
    )
    monkeypatch.setenv("EMAIL_HOST_PASSWORD", "sensitive-synthetic-password")
    with pytest.raises(CommandError, match="missing or stale"):
        call_command("process_email", health=True)
    output = io.StringIO()
    call_command("operations_status", stdout=output)
    assert "email_worker_stale" in json.loads(output.getvalue())["alerts"]

    email_runtime.record_heartbeat()
    call_command("process_email", health=True)
    output = io.StringIO()
    call_command("operations_status", stdout=output)
    snapshot = json.loads(output.getvalue())
    assert snapshot["email"]["worker_live"]
    assert snapshot["email"]["due"] == 1
    assert snapshot["email"]["oldest_due_seconds"] >= 150
    assert snapshot["email"]["states"]["uncertain"] == 1
    assert snapshot["email"]["recent_failure_categories"] == {"handoff_unknown": 1}
    assert "email_queue_old" in snapshot["alerts"]
    assert "email_handoff_uncertain" in snapshot["alerts"]
    assert "email_worker_stale" not in snapshot["alerts"]
    for secret in (user.email, token, str(due.pk), "sensitive-synthetic-password"):
        assert secret not in output.getvalue() + caplog.text
    for name in ("live/", "ready/", ""):
        response = APIClient().get("/api/v1/health/" + name)
        assert response.status_code == 200
        assert response.json() == {"service": "NOCTA", "status": "ok"}
    cache.delete(email_runtime.HEARTBEAT)


@pytest.mark.parametrize(
    "initial_email,stop_failure,start_failure",
    [
        ("running", False, False),
        ("exited", False, False),
        ("running", False, True),
        ("running", True, False),
        ("running", "unconfirmed", False),
    ],
)
def test_coordinated_backup_writer_lifecycle(
    tmp_path, monkeypatch, capsys, initial_email, stop_failure, start_failure
):
    config = tmp_path / "config.env"
    config.touch(mode=0o600)
    status = tmp_path / "status.json"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "coordinated_backup",
            "--compose-env",
            str(config),
            "--backup-env",
            str(config),
            "--media",
            str(tmp_path),
            "--output",
            str(tmp_path),
            "--recipient-cert",
            str(config),
            "--status-file",
            str(status),
            "--confirm-maintenance",
        ],
    )
    states = {"web": "running", "worker": "exited", "email-worker": initial_email}
    actions = []

    def inspect(command, *, text, stderr):
        assert "--profile" in command
        if "-q" in command:
            return "synthetic-db"
        return "\n".join(
            json.dumps({"Service": name, "State": state}) for name, state in states.items()
        )

    def run(command, **kwargs):
        for action in ("stop", "start"):
            if action in command:
                names = command[command.index(action) + 1 :]
                actions.append((action, names))
                for name in names:
                    if action == "stop" and stop_failure and name == "email-worker":
                        if stop_failure == "unconfirmed":
                            continue
                        raise subprocess.CalledProcessError(1, action)
                    if action == "start" and start_failure and name == "email-worker":
                        return subprocess.CompletedProcess(command, 1)
                    states[name] = "exited" if action == "stop" else "running"
                return subprocess.CompletedProcess(command, 0)
        assert Path(command[1]).name == "backup_restore.py"
        assert all(state == "exited" for state in states.values())
        actions.append(("backup", []))
        return subprocess.CompletedProcess(command, 0)

    monkeypatch.setattr(coordinated_backup.subprocess, "check_output", inspect)
    monkeypatch.setattr(coordinated_backup.subprocess, "run", run)
    result = coordinated_backup.main()
    expected = ["web", "email-worker"] if initial_email == "running" else ["web"]
    assert actions == [("stop", expected)] + ([] if stop_failure else [("backup", [])]) + [
        ("start", expected)
    ]
    assert result == int(bool(stop_failure or start_failure))
    record = json.loads(status.read_text())
    assert record["writer_restart_ok"] is not start_failure
    assert record["writers_quiesced"] is (not stop_failure)
    assert record["writer_states_before"]["email-worker"] == initial_email
    assert record["writer_states_after"]["email-worker"] == (
        "exited" if start_failure else initial_email
    )
    if start_failure:
        assert "email-worker=exited" in capsys.readouterr().err
    if stop_failure:
        assert "no snapshot was started" in capsys.readouterr().err
