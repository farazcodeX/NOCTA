import os

os.environ.setdefault("DJANGO_SECRET_KEY", "nocta-test-key-only-not-for-deployment-48201")
from .base import *

EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
DATABASES["default"]["CONN_MAX_AGE"] = 0
REST_FRAMEWORK["DEFAULT_THROTTLE_CLASSES"] = []

CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}

# No wall-clock sleeps in retry tests; production uses configured backoff.
NOCTA_RETRY_BACKOFF = 0
