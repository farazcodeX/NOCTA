"""Account email delivery against PostgreSQL with controlled, local backends."""

import hashlib
import json
import smtplib
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from io import StringIO
from threading import Event

import pytest
from django.contrib.auth import get_user_model
from django.core import mail
from django.core.management import call_command
from django.db import connection, connections, transaction
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts import email_delivery as delivery
from apps.accounts.models import AccountChallenge, AccountEmailDelivery
from apps.accounts.services import issue_challenge

pytestmark = pytest.mark.django_db(transaction=True)
State = AccountEmailDelivery.State


@pytest.fixture
def user():
    return get_user_model().objects.create_user(username="listener", email="listener@example.test")


@pytest.fixture
def clock(monkeypatch):
    class Clock:
        now = timezone.now()

        def advance(self, seconds):
            self.now += timedelta(seconds=seconds)

    clock = Clock()
    monkeypatch.setattr(timezone, "now", lambda: clock.now)
    return clock


def enqueue(user, purpose="verify"):
    assert issue_challenge(user, purpose)
    return AccountEmailDelivery.objects.latest("created_at")


class FakeSMTP(delivery.SMTPBackend):
    def __init__(self):
        super().__init__()
        self.calls = []
        self.send_error = None
        self.open_error = None
        self.close_error = None

    def open(self):
        if self.open_error:
            raise self.open_error

    def send_messages(self, messages):
        self.calls.extend(messages)
        if self.send_error:
            raise self.send_error
        return len(messages)

    def close(self):
        if self.close_error:
            raise self.close_error


@pytest.fixture
def smtp(monkeypatch):
    smtp = FakeSMTP()
    monkeypatch.setattr(delivery, "get_connection", lambda: smtp)
    return smtp


@pytest.mark.parametrize(
    "endpoint,purpose,subject",
    [
        ("verification", "verify", "Verify your email"),
        ("password-reset", "reset", "Reset your password"),
    ],
)
def test_intent_then_email_without_request_host_or_plaintext_in_storage(
    user, endpoint, purpose, subject, settings
):
    settings.ALLOWED_HOSTS = ["request-host.example", "untrusted.example"]
    settings.USE_X_FORWARDED_HOST = True
    response = APIClient().post(
        f"/api/v1/auth/{endpoint}/",
        {"email": user.email},
        HTTP_HOST="request-host.example",
        HTTP_X_FORWARDED_HOST="untrusted.example",
        HTTP_FORWARDED="host=another-untrusted.example",
    )
    assert response.status_code == 202
    assert not mail.outbox
    row = AccountEmailDelivery.objects.select_related("challenge").get()
    assert row.state == State.PENDING
    assert row.challenge.purpose == purpose
    call_command("process_email", once=True)
    row.refresh_from_db()
    assert row.state == State.SENT and row.attempts == 1
    (message,) = mail.outbox
    token = message.body.split()[-1]
    assert subject in message.subject and message.to == [user.email]
    assert hashlib.sha256(token.encode()).hexdigest() == row.challenge.digest
    assert token not in str(vars(row)) and token not in str(vars(row.challenge))
    assert "untrusted.example" not in message.body
    assert "request-host.example" not in message.body
    assert "http" not in message.body
    assert not delivery.process_one()
    assert AccountEmailDelivery.objects.count() == 1 and len(mail.outbox) == 1


def test_rollback_keeps_previous_challenge_and_its_intent(user):
    original = enqueue(user)
    with pytest.raises(RuntimeError, match="abort"):
        with transaction.atomic():
            assert issue_challenge(user, "verify")
            with pytest.raises(RuntimeError, match="durable"):
                delivery.process_one()
            raise RuntimeError("abort")
    assert not mail.outbox
    assert AccountChallenge.objects.count() == AccountEmailDelivery.objects.count() == 1
    original.challenge.refresh_from_db()
    assert not original.challenge.consumed
    assert delivery.process_one()
    assert len(mail.outbox) == 1


def test_temporary_smtp_rejection_retries_with_same_message_id(user, clock, smtp):
    row = enqueue(user)
    smtp.send_error = smtplib.SMTPDataError(451, b"private provider details")
    assert delivery.process_one()
    row.refresh_from_db()
    assert row.state == State.PENDING and row.last_failure == "smtp_temporary"
    assert row.available_at == clock.now + timedelta(seconds=30)
    assert (row.attempts, row.retries) == (1, 1)
    assert not delivery.process_one()
    clock.advance(30)
    smtp.send_error = None
    # SMTP accepted the message even if QUIT fails afterward.
    smtp.close_error = smtplib.SMTPServerDisconnected("private SMTP data")
    assert delivery.process_one()
    row.refresh_from_db()
    assert row.state == State.SENT and row.attempts == 2
    assert len(smtp.calls) == 2
    assert smtp.calls[0].extra_headers == smtp.calls[1].extra_headers
    assert smtp.calls[0].body == smtp.calls[1].body


def test_permanent_rejection_and_status_are_sanitized(user, smtp, caplog):
    row = enqueue(user)
    token = delivery.challenge_token(row.challenge)
    smtp.send_error = smtplib.SMTPRecipientsRefused({user.email: (550, token.encode())})
    assert delivery.process_one()
    row.refresh_from_db()
    assert row.state == State.FAILED and row.last_failure == "smtp_rejected"
    assert row.challenge.consumed
    assert not delivery.process_one()
    output = StringIO()
    call_command("process_email", status=True, stdout=output)
    data = json.loads(output.getvalue())
    assert data["states"][State.FAILED] == 1
    assert data["recent_failure_categories"] == {"smtp_rejected": 1}
    for sensitive in (token, user.email, str(row.pk), smtp.calls[0].body):
        assert sensitive not in output.getvalue() + caplog.text


def test_bounded_connection_retries_without_handoff(user, clock, smtp):
    row = enqueue(user)
    smtp.open_error = TimeoutError("credential-like private detail")
    for attempt, delay in enumerate((30, 60, 120), start=1):
        assert delivery.process_one()
        row.refresh_from_db()
        assert row.attempts == attempt and row.state == State.PENDING
        assert row.available_at == clock.now + timedelta(seconds=delay)
        assert not delivery.process_one()
        clock.advance(delay)
    assert delivery.process_one()
    row.refresh_from_db()
    assert row.state == State.FAILED and row.attempts == delivery.MAX_ATTEMPTS
    assert row.retries == 3 and smtp.calls == []
    assert not delivery.process_one()
    assert delivery.retry_delay(8) == timedelta(seconds=120)


def test_no_retry_past_challenge_expiry(user, clock, smtp, settings):
    settings.NOCTA_CHALLENGE_TTL_SECONDS = 30
    row = enqueue(user)
    smtp.open_error = TimeoutError()
    assert delivery.process_one()
    row.refresh_from_db()
    assert row.state == State.FAILED and row.retries == 0
    assert row.challenge.expires_at == clock.now + timedelta(seconds=30)


def test_expired_claim_is_recovered_and_stale_worker_cannot_start(user, clock, smtp):
    row = enqueue(user)
    stale = delivery.claim()
    assert stale.pk == row.pk
    assert not delivery.process_one()
    clock.advance(delivery.LEASE.total_seconds())
    assert delivery.process_one()
    row.refresh_from_db()
    assert row.state == State.PENDING and row.lease_recoveries == 1
    clock.advance(30)
    fresh = delivery.claim()
    assert fresh.pk == stale.pk and fresh.attempts == stale.attempts + 1
    delivery._deliver(stale)
    assert smtp.calls == []
    delivery._deliver(fresh)
    assert len(smtp.calls) == 1
    row.refresh_from_db()
    assert row.state == State.SENT


def test_crash_after_handoff_is_never_retried(user, clock, smtp):
    row = enqueue(user)
    smtp.send_error = SystemExit("simulated process loss after acceptance")
    with pytest.raises(SystemExit):
        delivery.process_one()
    row.refresh_from_db()
    assert row.state == State.SENDING and len(smtp.calls) == 1
    clock.advance(delivery.LEASE.total_seconds())
    assert delivery.delivery_status()["expired_leases"] == 1
    assert delivery.process_one()
    row.refresh_from_db()
    assert row.state == State.UNCERTAIN and row.last_failure == "handoff_lease_expired"
    assert row.lease_recoveries == 1 and row.retries == 0
    assert not row.challenge.consumed
    delivery._complete(row, State.SENDING, State.SENT)
    row.refresh_from_db()
    assert row.state == State.UNCERTAIN
    assert not delivery.process_one() and len(smtp.calls) == 1


def test_disconnect_during_handoff_is_uncertain(user, smtp):
    row = enqueue(user)
    smtp.send_error = smtplib.SMTPServerDisconnected("unknown acceptance")
    assert delivery.process_one()
    row.refresh_from_db()
    assert row.state == State.UNCERTAIN and row.last_failure == "handoff_unknown"
    assert not delivery.process_one()
    assert len(smtp.calls) == 1


def test_ineligible_pending_challenges_are_cancelled(user, clock, settings):
    settings.NOCTA_CHALLENGE_TTL_SECONDS = 60
    superseded = enqueue(user)
    clock.advance(1)
    expired = enqueue(user)
    clock.advance(60)
    assert delivery.process_one()
    assert delivery.process_one()
    for row in (superseded, expired):
        row.refresh_from_db()
        assert row.state == State.CANCELLED
    assert not mail.outbox


def test_key_rotation_does_not_send_a_token_that_fails_digest_verification(user, settings):
    row = enqueue(user)
    settings.SECRET_KEY += "-rotated"
    assert delivery.process_one()
    row.refresh_from_db()
    assert row.state == State.CANCELLED
    assert not mail.outbox


def test_postgresql_workers_skip_locked_rows_and_do_not_overlap_handoffs(user, smtp, monkeypatch):
    assert connection.vendor == "postgresql"
    row = enqueue(user)
    entered, release = Event(), Event()

    def hold_send(messages):
        smtp.calls.extend(messages)
        entered.set()
        assert release.wait(10)
        return 1

    monkeypatch.setattr(smtp, "send_messages", hold_send)

    def run():
        try:
            return delivery.process_one()
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as workers:
        with transaction.atomic():
            AccountEmailDelivery.objects.select_for_update().get(pk=row.pk)
            assert workers.submit(run).result(timeout=10) is False
        current = workers.submit(run)
        try:
            assert entered.wait(10)
            assert workers.submit(run).result(timeout=10) is False
        finally:
            release.set()
        assert current.result(timeout=10) is True
    row.refresh_from_db()
    assert row.state == State.SENT and row.attempts == 1 and len(smtp.calls) == 1
