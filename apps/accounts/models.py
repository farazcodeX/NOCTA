import uuid

from django.contrib.auth.models import AbstractUser
from django.db import models
from django.db.models.functions import Lower, Upper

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
        indexes = [
            models.Index(Upper("username"), name="user_username_iexact_idx"),
            models.Index(Upper("email"), name="user_email_iexact_idx"),
        ]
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


class AccountEmailDelivery(Entity):
    class State(models.TextChoices):
        PENDING = "pending"
        LEASED = "leased"
        SENDING = "sending"
        SENT = "sent"
        FAILED = "failed"
        UNCERTAIN = "uncertain"
        CANCELLED = "cancelled"

    challenge = models.OneToOneField(AccountChallenge, on_delete=models.CASCADE)
    state = models.CharField(max_length=12, choices=State.choices, default=State.PENDING)
    available_at = models.DateTimeField()
    lease_until = models.DateTimeField(null=True)
    attempts = models.PositiveSmallIntegerField(default=0)
    retries = models.PositiveSmallIntegerField(default=0)
    lease_recoveries = models.PositiveSmallIntegerField(default=0)
    last_failure = models.CharField(max_length=32, blank=True)
    last_failure_at = models.DateTimeField(null=True)

    class Meta:
        indexes = [
            models.Index(
                fields=["available_at", "id"],
                condition=models.Q(state="pending"),
                name="account_email_pending",
            ),
            models.Index(
                fields=["lease_until", "id"],
                condition=models.Q(state__in=["leased", "sending"]),
                name="account_email_leased",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(state__in=["leased", "sending"], lease_until__isnull=False)
                    | (
                        ~models.Q(state__in=["leased", "sending"])
                        & models.Q(lease_until__isnull=True)
                    )
                ),
                name="account_email_lease_state",
            ),
        ]


class ApiRateBucket(models.Model):
    key = models.CharField(max_length=64, primary_key=True)
    hits = models.PositiveIntegerField()
    expires_at = models.DateTimeField(db_index=True)
