"""Exact shared admission for account operations using PostgreSQL row conflicts."""

import logging
from collections.abc import Mapping

from django.db import DatabaseError, connection, transaction
from django.utils.crypto import salted_hmac
from rest_framework.exceptions import APIException, Throttled
from rest_framework.settings import api_settings
from rest_framework.throttling import BaseThrottle, SimpleRateThrottle

logger = logging.getLogger(__name__)

_ADMIT = """
INSERT INTO accounts_apiratebucket AS bucket (key, hits, expires_at)
VALUES (%s, 1, statement_timestamp() + %s * interval '1 second')
ON CONFLICT (key) DO UPDATE SET
    hits = CASE WHEN bucket.expires_at <= statement_timestamp() THEN 1 ELSE bucket.hits + 1 END,
    expires_at = CASE WHEN bucket.expires_at <= statement_timestamp()
                   THEN EXCLUDED.expires_at ELSE bucket.expires_at END
WHERE bucket.expires_at <= statement_timestamp() OR bucket.hits < %s
RETURNING hits
"""


class AccountLimiterUnavailable(APIException):
    status_code = 503
    default_detail = "Account service temporarily unavailable."
    default_code = "account_service_unavailable"


def derived_key(namespace, identity):
    return salted_hmac("nocta.api-rate.v1." + namespace, identity, algorithm="sha256").hexdigest()


def admit(budgets):
    try:
        # All dimensions commit together. Sorting keys makes lock order stable
        # even when requests share only some dimensions.
        with transaction.atomic(), connection.cursor() as cursor:
            for key, limit, seconds in sorted(budgets):
                cursor.execute(_ADMIT, (key, seconds, limit))
                if cursor.fetchone() is not None:
                    continue
                cursor.execute(
                    "SELECT GREATEST(1, ceil(extract(epoch FROM expires_at - statement_timestamp()))) "
                    "FROM accounts_apiratebucket WHERE key = %s",
                    (key,),
                )
                row = cursor.fetchone()
                raise Throttled(wait=int(row[0]) if row else 1)
    except DatabaseError:
        logger.warning("account_rate_storage_unavailable")
        raise AccountLimiterUnavailable() from None


class AccountThrottle(BaseThrottle):
    THROTTLE_RATES = api_settings.DEFAULT_THROTTLE_RATES

    def budget(self, scope, namespace, identity):
        limit, seconds = SimpleRateThrottle.parse_rate(self, self.THROTTLE_RATES[scope])
        return derived_key(namespace, identity), limit, seconds


class AccountOperationThrottle(AccountThrottle):
    def allow_request(self, request, view):
        source = request.META.get("REMOTE_ADDR") or "unknown"
        principal = f"user:{request.user.pk}" if request.user.is_authenticated else f"ip:{source}"
        namespace = "account_" + getattr(view, "account_operation", "security")
        scope = getattr(view, "account_rate_scope", namespace)
        operation_identity = (
            principal if getattr(view, "account_scoped_operation", False) else source
        )
        budgets = [
            self.budget("auth", "auth", principal),
            self.budget(scope, namespace, operation_identity),
        ]
        field = getattr(view, "identity_field", None)
        if field and isinstance(request.data, Mapping):
            identifier = request.data.get(field)
            if isinstance(identifier, str) and identifier.strip():
                identity = identifier.strip().lower()
                if getattr(view, "source_scoped_identity", False):
                    identity = f"{source}\0{identity}"
                budgets.append(self.budget(scope, namespace + ".identity", identity))
        admit(budgets)
        return True


class AccountProfileThrottle(AccountThrottle):
    def allow_request(self, request, view):
        if request.method in {"PUT", "PATCH"} and request.user.is_authenticated:
            admit([self.budget("account_profile", "account_profile", str(request.user.pk))])
        return True


class StaffMFAThrottle(AccountThrottle):
    def allow_request(self, request, view):
        admit([self.budget("staff_mfa", "staff_mfa", str(request.user.pk))])
        return True
