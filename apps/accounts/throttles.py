"""Shared cache-backed abuse controls; no raw account identifiers in cache keys."""

from collections.abc import Mapping

from django.utils.crypto import salted_hmac
from rest_framework.throttling import SimpleRateThrottle


class AccountOperationThrottle(SimpleRateThrottle):
    def allow_request(self, request, view):
        self.scope = "account_" + getattr(view, "account_operation", "security")
        self.rate = self.get_rate()
        self.num_requests, self.duration = self.parse_rate(self.rate)
        return super().allow_request(request, view)

    def get_rate(self):
        # Scope is selected per view after this throttle is constructed.
        return self.THROTTLE_RATES.get(getattr(self, "scope", "account_security"))

    def get_cache_key(self, request, view):
        return self.cache_format % {"scope": self.scope, "ident": self.get_ident(request)}


class AccountIdentityThrottle(AccountOperationThrottle):
    def get_cache_key(self, request, view):
        if not isinstance(request.data, Mapping):
            return None
        identifier = request.data.get("username") or request.data.get("email")
        if not isinstance(identifier, str):
            return None
        digest = salted_hmac(
            "nocta.account-rate", identifier.strip().lower(), algorithm="sha256"
        ).hexdigest()
        return self.cache_format % {"scope": self.scope + "_identity", "ident": digest}
