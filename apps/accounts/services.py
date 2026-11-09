import hashlib
import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.mail import send_mail
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .models import AccountChallenge


def issue_challenge(user, purpose):
    token = secrets.token_urlsafe(48)
    AccountChallenge.objects.create(
        user=user,
        purpose=purpose,
        digest=hashlib.sha256(token.encode()).hexdigest(),
        expires_at=timezone.now() + timedelta(hours=1),
    )
    send_mail(
        "NOCTA " + purpose,
        "Use this one-time token with the NOCTA API: " + token,
        settings.DEFAULT_FROM_EMAIL,
        [user.email],
    )


@transaction.atomic
def consume_challenge(token, purpose, password=None):
    digest = hashlib.sha256(token.encode()).hexdigest()
    challenge = (
        AccountChallenge.objects.select_for_update()
        .filter(digest=digest, purpose=purpose, consumed=False, expires_at__gt=timezone.now())
        .first()
    )
    if not challenge:
        raise ValidationError("Invalid or expired token")
    user = get_user_model().objects.select_for_update().get(pk=challenge.user_id)
    if not user.is_active:
        raise ValidationError("Invalid or expired token")
    if purpose == "reset":
        validate_password(password, user)
        user.set_password(password)
        user.token_version += 1
    else:
        user.verified = True
    user.save()
    challenge.consumed = True
    challenge.save(update_fields=["consumed"])
