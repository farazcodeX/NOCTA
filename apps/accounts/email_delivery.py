"""Durable, fenced account email delivery through the configured Django backend."""

import base64
import hashlib
import logging
import smtplib
import ssl
from datetime import timedelta
from pathlib import Path

from django.conf import settings
from django.core.mail import EmailMessage, get_connection
from django.core.mail.backends.smtp import EmailBackend as SMTPBackend
from django.db import transaction
from django.db.models import Count, Min, Sum
from django.utils import timezone
from django.utils.crypto import constant_time_compare, salted_hmac

from .models import AccountChallenge, AccountEmailDelivery

Delivery = AccountEmailDelivery
State = Delivery.State
MAX_ATTEMPTS = 4
LEASE = timedelta(minutes=5)
logger = logging.getLogger(__name__)


def challenge_token(challenge):
    identity = f"{challenge.id}:{challenge.user_id}:{challenge.purpose}:{challenge.user.email}"
    digest = salted_hmac("nocta.account-email.v1", identity, algorithm="sha384").digest()
    return base64.urlsafe_b64encode(digest).decode("ascii")


def retry_delay(attempt):
    return timedelta(seconds=min(30 * 2 ** (attempt - 1), 120))


def _finish(delivery, state, *, failure="", retry=False, recovered=False):
    now = timezone.now()
    fields = ["state", "lease_until", "updated_at"]
    delivery.state = state
    delivery.lease_until = None
    delivery.updated_at = now
    if recovered:
        delivery.lease_recoveries += 1
        fields.append("lease_recoveries")
    if failure:
        delivery.last_failure = failure
        delivery.last_failure_at = now
        fields.extend(["last_failure", "last_failure_at"])
    if retry:
        available = now + retry_delay(delivery.attempts)
        if delivery.attempts < MAX_ATTEMPTS and available < delivery.challenge.expires_at:
            delivery.state = State.PENDING
            delivery.available_at = available
            delivery.retries += 1
            fields.extend(["available_at", "retries"])
    delivery.save(update_fields=fields)
    if delivery.state == State.FAILED:
        # A definite non-handoff preserves the former terminal failure behavior.
        AccountChallenge.objects.filter(pk=delivery.challenge_id).update(consumed=True)


def _locked_deliveries():
    return Delivery.objects.select_for_update(skip_locked=True)


@transaction.atomic(durable=True)
def recover_one():
    delivery = (
        _locked_deliveries()
        .filter(state__in=[State.LEASED, State.SENDING], lease_until__lte=timezone.now())
        .order_by("lease_until", "pk")
        .first()
    )
    if delivery is None:
        return False
    if delivery.state == State.SENDING:
        _finish(delivery, State.UNCERTAIN, failure="handoff_lease_expired", recovered=True)
    else:
        _finish(delivery, State.FAILED, failure="claim_lease_expired", retry=True, recovered=True)
    return True


@transaction.atomic(durable=True)
def claim():
    now = timezone.now()
    delivery = (
        _locked_deliveries()
        .filter(state=State.PENDING, available_at__lte=now)
        .order_by("available_at", "pk")
        .first()
    )
    if delivery is None:
        return None
    delivery.state = State.LEASED
    delivery.attempts += 1
    delivery.lease_until = now + LEASE
    delivery.save(update_fields=["state", "attempts", "lease_until", "updated_at"])
    return delivery


def _current(delivery, state):
    return Delivery.objects.select_for_update().filter(
        pk=delivery.pk, attempts=delivery.attempts, state=state
    )


@transaction.atomic(durable=True)
def _prepare(delivery, *, begin_handoff=False):
    current = _current(delivery, State.LEASED).filter(lease_until__gt=timezone.now()).first()
    if current is None:
        return None
    challenge = AccountChallenge.objects.select_related("user").get(pk=current.challenge_id)
    token = challenge_token(challenge)
    user = challenge.user
    if (
        challenge.consumed
        or challenge.expires_at <= timezone.now()
        or not user.is_active
        or (challenge.purpose == "verify" and user.verified)
        or not constant_time_compare(challenge.digest, hashlib.sha256(token.encode()).hexdigest())
    ):
        _finish(current, State.CANCELLED)
        return None
    if not begin_handoff:
        return True
    current.state = State.SENDING
    current.lease_until = timezone.now() + LEASE
    current.save(update_fields=["state", "lease_until", "updated_at"])
    action = "Verify your email" if challenge.purpose == "verify" else "Reset your password"
    return EmailMessage(
        subject=f"NOCTA — {action}",
        body=(
            f"{action} using the latest token you requested. "
            "It expires and can only be used once. Ignore this message if you did not request it.\n\n"
            f"Use this one-time token with the NOCTA API: {token}"
        ),
        from_email=settings.DEFAULT_FROM_EMAIL,
        to=[user.email],
        headers={"Message-ID": f"<{current.pk}@nocta.invalid>"},
    )


@transaction.atomic(durable=True)
def _complete(delivery, expected, state, **outcome):
    current = _current(delivery, expected).first()
    if current is not None:
        _finish(current, state, **outcome)


def _failure(error, *, started, smtp):
    if smtp and isinstance(error, smtplib.SMTPRecipientsRefused):
        codes = [code for code, _ in error.recipients.values()]
    elif smtp and (
        isinstance(error, (smtplib.SMTPDataError, smtplib.SMTPSenderRefused))
        or (not started and isinstance(error, smtplib.SMTPResponseException))
    ):
        codes = [error.smtp_code]
    else:
        codes = []
    if codes and all(400 <= code < 500 for code in codes):
        return State.FAILED, "smtp_temporary", True
    if codes and all(400 <= code < 600 for code in codes):
        return State.FAILED, "smtp_rejected", False
    if started:
        return State.UNCERTAIN, "handoff_unknown", False
    if isinstance(error, OSError) and not isinstance(
        error, (ssl.SSLError, smtplib.SMTPNotSupportedError, PermissionError)
    ):
        return State.FAILED, "connection_failure", True
    return State.FAILED, "backend_configuration", False


def _backend():
    if settings.EMAIL_BACKEND == "django.core.mail.backends.filebased.EmailBackend":
        path = Path(settings.EMAIL_FILE_PATH)
        path.mkdir(mode=0o700, parents=True, exist_ok=True)
        if path.is_symlink() or path.stat().st_mode & 0o077:
            raise PermissionError("Email capture directory must be private")
    return get_connection()


def _deliver(delivery):
    backend = None
    started = False
    if not _prepare(delivery):
        return
    try:
        backend = _backend()
        if isinstance(backend, SMTPBackend):
            # Establish the connection before the handoff boundary. An explicit
            # open also keeps SMTP QUIT errors out of send_messages().
            backend.open()
    except Exception as error:
        state, failure, retry = _failure(
            error, started=False, smtp=isinstance(backend, SMTPBackend)
        )
        _complete(delivery, State.LEASED, state, failure=failure, retry=retry)
    else:
        message = _prepare(delivery, begin_handoff=True)
        if message is not None:
            started = True
            try:
                accepted = backend.send_messages([message])
            except Exception as error:
                state, failure, retry = _failure(
                    error, started=True, smtp=isinstance(backend, SMTPBackend)
                )
                _complete(delivery, State.SENDING, state, failure=failure, retry=retry)
            else:
                if accepted == 1:
                    _complete(delivery, State.SENDING, State.SENT)
                else:
                    _complete(delivery, State.SENDING, State.UNCERTAIN, failure="handoff_unknown")
    finally:
        if backend is not None:
            try:
                backend.close()
            except Exception:
                logger.warning(
                    "account_email_backend_close_failed"
                    if started
                    else "account_email_connection_cleanup_failed"
                )


def process_one():
    if recover_one():
        return True
    delivery = claim()
    if delivery is None:
        return False
    _deliver(delivery)
    return True


def delivery_status():
    now = timezone.now()
    states = {state: 0 for state in State.values}
    states.update(
        (row["state"], row["count"])
        for row in Delivery.objects.values("state").annotate(count=Count("pk"))
    )
    oldest = Delivery.objects.filter(state=State.PENDING).aggregate(value=Min("created_at"))[
        "value"
    ]
    due = Delivery.objects.filter(state=State.PENDING, available_at__lte=now).aggregate(
        count=Count("pk"), oldest=Min("available_at")
    )
    recent = now - timedelta(days=1)
    terminal = Delivery.objects.filter(last_failure_at__gte=recent)
    totals = Delivery.objects.aggregate(
        retries=Sum("retries", default=0), lease_recoveries=Sum("lease_recoveries", default=0)
    )
    return {
        "states": states,
        **totals,
        "oldest_pending_seconds": int((now - oldest).total_seconds()) if oldest else None,
        "due": due["count"],
        "oldest_due_seconds": int((now - due["oldest"]).total_seconds()) if due["oldest"] else None,
        "recent_uncertain": terminal.filter(state=State.UNCERTAIN).count(),
        "recent_failed": terminal.filter(state=State.FAILED).count(),
        "expired_leases": Delivery.objects.filter(lease_until__lte=now).count(),
        "recent_failure_categories": {
            row["last_failure"]: row["count"]
            for row in terminal.values("last_failure").annotate(count=Count("pk"))
        },
    }
