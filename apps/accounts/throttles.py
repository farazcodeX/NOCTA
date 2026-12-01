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
        field = getattr(view, "identity_field", None)
        if field is None:
            return None
        identifier = request.data.get(field)
        if not isinstance(identifier, str):
            return None
        identity = identifier.strip().lower()
        if getattr(view, "source_scoped_identity", False):
            identity = f"{self.get_ident(request)}\0{identity}"
        digest = salted_hmac("nocta.account-rate", identity, algorithm="sha256").hexdigest()
        return self.cache_format % {"scope": self.scope + "_identity", "ident": digest}


class AccountProfileThrottle(SimpleRateThrottle):
    scope = "account_profile"

    def get_cache_key(self, request, view):
        if request.method not in {"PUT", "PATCH"} or not request.user.is_authenticated:
            return None
        digest = salted_hmac(
            "nocta.profile-rate", str(request.user.pk), algorithm="sha256"
        ).hexdigest()
        return self.cache_format % {"scope": self.scope, "ident": digest}
