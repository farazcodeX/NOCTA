import uuid

from django.contrib.auth.models import AbstractUser
from django.db import models
from django.db.models.functions import Lower

from nocta.api import Entity


class User(AbstractUser):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    email = models.EmailField(unique=True)
    biography = models.TextField(blank=True, max_length=2000)
    avatar = models.ImageField(upload_to="avatars/", blank=True)
    private = models.BooleanField(default=False)
    verified = models.BooleanField(default=False)
    token_version = models.PositiveIntegerField(default=0)
    quota_bytes = models.PositiveBigIntegerField(default=1073741824)
    used_bytes = models.PositiveBigIntegerField(default=0)

    class Meta:
        constraints = [
            models.UniqueConstraint(Lower("username"), name="user_username_ci"),
            models.UniqueConstraint(Lower("email"), name="user_email_ci"),
            models.CheckConstraint(
                condition=models.Q(used_bytes__lte=models.F("quota_bytes")), name="user_quota_limit"
            ),
        ]


class AccountChallenge(Entity):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    digest = models.CharField(max_length=64, unique=True)
    purpose = models.CharField(max_length=12, choices=[("verify", "verify"), ("reset", "reset")])
    expires_at = models.DateTimeField()
    consumed = models.BooleanField(default=False)


class AuthSession(Entity):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="auth_sessions")
    token_version = models.PositiveIntegerField()
    refresh_digest = models.CharField(max_length=64)
    expires_at = models.DateTimeField()
    last_used_at = models.DateTimeField()
    revoked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        indexes = [
            models.Index(fields=["user", "-created_at"], name="account_session_user_created")
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(expires_at__gt=models.F("created_at")),
                name="account_session_expiry_after_creation",
            ),
        ]
