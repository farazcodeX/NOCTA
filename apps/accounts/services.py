"""One-time account challenges. User lock serializes issue/consume/revocation."""

import hashlib
import logging
import secrets
from datetime import timedelta
from smtplib import SMTPException

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.mail import send_mail
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .models import AccountChallenge
from .sessions import revoke_all_sessions

logger = logging.getLogger(__name__)


def send_account_email(user, purpose, token):
    # Only the configured backend receives the raw token. No URL/host from request.
    return send_mail(
        "NOCTA " + purpose,
        "Use this one-time token with the NOCTA API: " + token,
        settings.DEFAULT_FROM_EMAIL,
        [user.email],
    )


def issue_challenge(user, purpose):
    if purpose not in {"verify", "reset"}:
        raise ValueError("Unsupported challenge purpose")
    token = secrets.token_urlsafe(48)
    with transaction.atomic():
        locked = get_user_model().objects.select_for_update().get(pk=user.pk)
        if not locked.is_active or (purpose == "verify" and locked.verified):
            return False
        # Invalidate every older challenge of this purpose, including concurrent resends.
        AccountChallenge.objects.filter(user=locked, purpose=purpose, consumed=False).update(
            consumed=True
        )
        challenge = AccountChallenge.objects.create(
            user=locked,
            purpose=purpose,
            digest=hashlib.sha256(token.encode()).hexdigest(),
            expires_at=timezone.now() + timedelta(seconds=settings.NOCTA_CHALLENGE_TTL_SECONDS),
        )
    try:
        # SMTP stays outside the row-lock transaction. Delivery can be moved to
        # an outbox later; synchronous failures never reveal account eligibility.
        if send_account_email(locked, purpose, token) != 1:
            raise OSError("Email not accepted")
    except (SMTPException, OSError):
        AccountChallenge.objects.filter(pk=challenge.pk).update(consumed=True)
        logger.error("account_email_delivery_failed")
        return False
    return True


@transaction.atomic
def consume_challenge(token, purpose, password=None):
    digest = hashlib.sha256(token.encode()).hexdigest()
    # Discover owner without locking, then consistently lock user before challenge.
    owner = (
        AccountChallenge.objects.filter(digest=digest, purpose=purpose)
        .values_list("user_id", flat=True)
        .first()
    )
    if owner is None:
        raise ValidationError("Invalid or expired token")
    user = get_user_model().objects.select_for_update().filter(pk=owner, is_active=True).first()
    challenge = (
        AccountChallenge.objects.select_for_update()
        .filter(
            digest=digest,
            purpose=purpose,
            consumed=False,
            expires_at__gt=timezone.now(),
        )
        .first()
    )
    if not user or not challenge or (purpose == "verify" and user.verified):
        raise ValidationError("Invalid or expired token")
    if purpose == "reset":
        validate_password(password, user)
        user.set_password(password)
        user.save(update_fields=["password"])
        revoke_all_sessions(user)
    else:
        user.verified = True
        user.save(update_fields=["verified"])
    AccountChallenge.objects.filter(user=user, purpose=purpose, consumed=False).update(
        consumed=True
    )
