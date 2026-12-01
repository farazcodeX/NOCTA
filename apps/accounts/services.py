"""One-time account challenges. User lock serializes issue/consume/revocation."""

import hashlib
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .email_delivery import challenge_token
from .models import AccountChallenge, AccountEmailDelivery
from .sessions import revoke_all_sessions


PUBLIC_REQUEST_COOLDOWN = timedelta(minutes=1)


def issue_challenge(user, purpose, *, public_request=False):
    if purpose not in {"verify", "reset"}:
        raise ValueError("Unsupported challenge purpose")
    with transaction.atomic():
        locked = get_user_model().objects.select_for_update().get(pk=user.pk)
        if not locked.is_active or (purpose == "verify" and locked.verified):
            return False
        now = timezone.now()
        if public_request:
            # Serialize issuance even when the shared cache admits simultaneous requests.
            # A public request cannot invalidate an earlier link.
            if AccountChallenge.objects.filter(
                user=locked, purpose=purpose, created_at__gt=now - PUBLIC_REQUEST_COOLDOWN
            ).exists():
                return False
        else:
            AccountChallenge.objects.filter(user=locked, purpose=purpose, consumed=False).update(
                consumed=True
            )
        challenge = AccountChallenge(
            user=locked,
            purpose=purpose,
            expires_at=now + timedelta(seconds=settings.NOCTA_CHALLENGE_TTL_SECONDS),
        )
        challenge.digest = hashlib.sha256(challenge_token(challenge).encode()).hexdigest()
        challenge.save(force_insert=True)
        AccountEmailDelivery.objects.create(challenge=challenge, available_at=now)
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
