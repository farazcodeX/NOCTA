from .base import *

if len(SECRET_KEY) < 50:
    raise ImproperlyConfigured("Use a random DJANGO_SECRET_KEY of at least 50 characters")
if not os.environ.get("DJANGO_ALLOWED_HOSTS"):
    raise ImproperlyConfigured("Production requires DJANGO_ALLOWED_HOSTS")
if NOCTA_DELIVERY != "nginx":
    raise ImproperlyConfigured(
        "Production requires NOCTA_DELIVERY=nginx and an internal media location"
    )
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_SSL_REDIRECT = True
SECURE_HSTS_SECONDS = 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True

# Enable only when the application is reachable exclusively through trusted ingress.
if os.getenv("NOCTA_TRUST_PROXY") == "1":
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
