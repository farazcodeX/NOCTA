"""Stateful JWT lifecycle. Lock User before AuthSession for all mutations."""

import hashlib
import uuid
from datetime import datetime, timezone as datetime_timezone

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.utils import timezone
from django.utils.crypto import constant_time_compare
from rest_framework.exceptions import AuthenticationFailed, NotFound
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.settings import api_settings
from rest_framework_simplejwt.token_blacklist.models import OutstandingToken
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.utils import get_md5_hash_password

from .models import AuthSession


class SessionRefreshToken(RefreshToken):
    """Use SimpleJWT validation/blacklisting, without persisting raw credentials."""

    @classmethod
    @transaction.atomic
    def for_user(cls, user):
        token = super().for_user(user)
        OutstandingToken.objects.filter(jti=token["jti"]).update(token="")
        return token

    @transaction.atomic
    def outstand(self):
        result = super().outstand()
        OutstandingToken.objects.filter(jti=self["jti"]).update(token="")
        return result

    @transaction.atomic
    def blacklist(self):
        result = super().blacklist()
        OutstandingToken.objects.filter(jti=self["jti"]).update(token="")
        return result


def digest_jti(token):
    return hashlib.sha256(token["jti"].encode()).hexdigest()


def session_id(token):
    try:
        return uuid.UUID(str(token["sid"]))
    except (KeyError, TypeError, ValueError):
        raise AuthenticationFailed("Invalid session") from None


def valid_session(token, user, *, lock=False, allow_restricted=False):
    from apps.moderation.policy import require_capability

    if token.get("moderation_only") and not allow_restricted:
        raise AuthenticationFailed("Restricted session")
    if not allow_restricted:
        require_capability(user, "suspend")
    if not user.is_active or token.get("version") != user.token_version:
        raise AuthenticationFailed("Session revoked")
    sessions = AuthSession.objects.select_for_update() if lock else AuthSession.objects
    session = sessions.filter(
        pk=session_id(token),
        user=user,
        token_version=user.token_version,
        revoked_at__isnull=True,
        expires_at__gt=timezone.now(),
    ).first()
    if not session:
        raise AuthenticationFailed("Session revoked")
    return session


@transaction.atomic
def issue_session(user, *, restricted=False):
    locked = get_user_model().objects.select_for_update().get(pk=user.pk)
    # A password/status change after authentication must not issue a fresh session.
    if not locked.is_active or locked.password != user.password:
        raise AuthenticationFailed("No active account found with the given credentials")
    from apps.moderation.policy import require_capability

    if not restricted:
        require_capability(locked, "suspend")
    token = SessionRefreshToken.for_user(locked)
    if restricted:
        token["moderation_only"] = True
    token["version"] = locked.token_version
    session = AuthSession.objects.create(
        user=locked,
        token_version=locked.token_version,
        refresh_digest=digest_jti(token),
        expires_at=datetime.fromtimestamp(token["exp"], datetime_timezone.utc),
        last_used_at=timezone.now(),
    )
    token["sid"] = str(session.pk)
    return token


@transaction.atomic
def rotate_session(raw):
    token = SessionRefreshToken(raw)
    try:
        user = get_user_model().objects.select_for_update().get(pk=token["user_id"])
    except (KeyError, ValueError, TypeError, DjangoValidationError, get_user_model().DoesNotExist):
        raise TokenError("Invalid session") from None
    # Re-verify under the lock: another request may have rotated this token.
    token = SessionRefreshToken(raw)
    session = valid_session(token, user, lock=True)
    if token.get(api_settings.REVOKE_TOKEN_CLAIM) != get_md5_hash_password(user.password):
        raise AuthenticationFailed("Session revoked")
    if not constant_time_compare(session.refresh_digest, digest_jti(token)):
        raise TokenError("Refresh token already used")
    token.blacklist()
    token.set_jti()
    token.set_iat()
    # Absolute lifetime: rotation does not silently extend the device session.
    token["exp"] = int(session.expires_at.timestamp())
    token.outstand()
    session.refresh_digest = digest_jti(token)
    session.last_used_at = timezone.now()
    session.save(update_fields=["refresh_digest", "last_used_at", "updated_at"])
    return {"access": str(token.access_token), "refresh": str(token)}


@transaction.atomic
def revoke_all_sessions(user):
    locked = get_user_model().objects.select_for_update().get(pk=user.pk)
    locked.token_version += 1
    locked.save(update_fields=["token_version"])
    AuthSession.objects.filter(user=locked, revoked_at__isnull=True).update(
        revoked_at=timezone.now()
    )
    return locked


@transaction.atomic
def revoke_session(user, pk):
    get_user_model().objects.select_for_update().get(pk=user.pk)
    session = AuthSession.objects.select_for_update().filter(pk=pk, user=user).first()
    if not session:
        raise NotFound()
    if session.revoked_at is None:
        session.revoked_at = timezone.now()
        session.save(update_fields=["revoked_at", "updated_at"])
