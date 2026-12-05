import re

from .base import *

if len(SECRET_KEY) < 50 or len(set(SECRET_KEY)) < 5 or SECRET_KEY.startswith("django-insecure-"):
    raise ImproperlyConfigured("Use a strong random DJANGO_SECRET_KEY of at least 50 characters")
if not ALLOWED_HOSTS or not os.environ.get("DJANGO_ALLOWED_HOSTS"):
    raise ImproperlyConfigured("Production requires DJANGO_ALLOWED_HOSTS")
if any(not re.fullmatch(r"[A-Za-z0-9.-]+|\[[0-9a-fA-F:]+\]", host) for host in ALLOWED_HOSTS):
    raise ImproperlyConfigured(
        "Production requires explicit DJANGO_ALLOWED_HOSTS without wildcards"
    )
for name in ("POSTGRES_DB", "POSTGRES_USER", "POSTGRES_PASSWORD", "POSTGRES_HOST"):
    if not os.environ.get(name, "").strip():
        raise ImproperlyConfigured(f"Production requires {name}")
validate_origins("CORS_ALLOWED_ORIGINS", CORS_ALLOWED_ORIGINS, https_only=True)
validate_origins("CSRF_TRUSTED_ORIGINS", CSRF_TRUSTED_ORIGINS, https_only=True)
if NOCTA_DELIVERY != "nginx":
    raise ImproperlyConfigured(
        "Production requires NOCTA_DELIVERY=nginx and an internal media location"
    )
NOCTA_REQUIRE_DECODER_APPARMOR = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_SSL_REDIRECT = True
# Socket-local container readiness has no forwarded HTTPS state. Public ingress
# still serves these health endpoints only over TLS.
SECURE_REDIRECT_EXEMPT = [r"^api/v1/health/ready/$"]
SECURE_HSTS_SECONDS = env_int("NOCTA_HSTS_SECONDS", 0, maximum=31536000)
SECURE_HSTS_INCLUDE_SUBDOMAINS = env_bool("NOCTA_HSTS_INCLUDE_SUBDOMAINS", False)
SECURE_HSTS_PRELOAD = env_bool("NOCTA_HSTS_PRELOAD", False)
SECURE_REFERRER_POLICY = "no-referrer"

# Enable only when the application is reachable exclusively through trusted ingress.
if env_bool("NOCTA_TRUST_PROXY"):
    if not NOCTA_TRUSTED_PROXIES:
        raise ImproperlyConfigured("NOCTA_TRUST_PROXY requires explicit NOCTA_TRUSTED_PROXIES")
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
