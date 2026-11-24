"""Production readiness and private liveness for account email."""

import os
from datetime import datetime

from django.conf import settings
from django.core.cache import cache
from django.db import connection
from django.utils import timezone

from nocta.operations.database import check_runtime

from .models import AccountChallenge, AccountEmailDelivery, User

HEARTBEAT = "nocta-email-worker"
STALE_AFTER = 120
CACHE_LIFETIME = 300
RELEASE_MIGRATION = "0003_accountemaildelivery"


def record_heartbeat():
    cache.set(HEARTBEAT, timezone.now().isoformat(), timeout=CACHE_LIFETIME)


def heartbeat_age(now):
    try:
        return max(0, int((now - datetime.fromisoformat(cache.get(HEARTBEAT))).total_seconds()))
    except (ValueError, TypeError):
        return None


def check_release():
    for name in ("EMAIL_HOST", "EMAIL_HOST_USER", "EMAIL_HOST_PASSWORD", "DEFAULT_FROM_EMAIL"):
        if not os.getenv(name, "").strip():
            raise ValueError("SMTP configuration is incomplete")
    if (
        settings.EMAIL_BACKEND != "django.core.mail.backends.smtp.EmailBackend"
        or not settings.EMAIL_USE_TLS
    ):
        raise ValueError("SMTP with TLS is required")

    cache_table = settings.CACHES["default"]["LOCATION"]
    connection.ensure_connection()
    check_runtime(connection.connection)
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT EXISTS (SELECT 1 FROM django_migrations WHERE app = %s AND name = %s)",
            ("accounts", RELEASE_MIGRATION),
        )
        if not cursor.fetchone()[0]:
            raise ValueError("Email migration is required")
        for table, privilege in [
            (User._meta.db_table, "SELECT"),
            (AccountChallenge._meta.db_table, "SELECT"),
            (AccountChallenge._meta.db_table, "UPDATE"),
            (AccountEmailDelivery._meta.db_table, "SELECT"),
            (AccountEmailDelivery._meta.db_table, "UPDATE"),
            (cache_table, "SELECT"),
            (cache_table, "INSERT"),
            (cache_table, "UPDATE"),
            (cache_table, "DELETE"),
        ]:
            cursor.execute("SELECT has_table_privilege(%s, %s)", (table, privilege))
            if not cursor.fetchone()[0]:
                raise ValueError("Email runtime grants are required")
