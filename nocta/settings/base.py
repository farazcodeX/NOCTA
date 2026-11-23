import os
import re
from datetime import timedelta
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

from nocta.config import env_bool, env_int, env_list, validate_origins

BASE_DIR = Path(__file__).resolve().parents[2]
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "")
if not SECRET_KEY.strip():
    raise ImproperlyConfigured("DJANGO_SECRET_KEY is required")
DEBUG = False
ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1")
INSTALLED_APPS = [
    "apps.moderation.admin_config.ModerationAdminConfig",
    "django_otp",
    "django_otp.plugins.otp_totp",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.postgres",
    "rest_framework",
    "rest_framework_simplejwt.token_blacklist",
    "corsheaders",
    "drf_spectacular",
    "django_filters",
    "apps.accounts",
    "apps.catalog",
    "apps.audio",
    "apps.social",
    "apps.moderation",
    "apps.discovery",
    "apps.rights",
]
MIDDLEWARE = [
    "nocta.observability.RequestLoggingMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django_otp.middleware.OTPMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
ROOT_URLCONF = "nocta.urls"
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ]
        },
    }
]
WSGI_APPLICATION = "nocta.wsgi.application"
ASGI_APPLICATION = "nocta.asgi.application"
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.getenv("POSTGRES_DB", "nocta"),
        "USER": os.getenv("POSTGRES_USER", "nocta"),
        "PASSWORD": os.getenv("POSTGRES_PASSWORD", ""),
        "HOST": os.getenv("POSTGRES_HOST", "127.0.0.1"),
        "PORT": env_int("POSTGRES_PORT", 5432, minimum=1, maximum=65535),
        "CONN_MAX_AGE": env_int("POSTGRES_CONN_MAX_AGE", 60),
        "CONN_HEALTH_CHECKS": True,
        "ATOMIC_REQUESTS": False,
        "OPTIONS": {"connect_timeout": env_int("POSTGRES_CONNECT_TIMEOUT", 5, minimum=1)},
    }
}
sslmode = os.getenv("POSTGRES_SSLMODE", "prefer")
if sslmode not in {"disable", "allow", "prefer", "require", "verify-ca", "verify-full"}:
    raise ImproperlyConfigured("POSTGRES_SSLMODE is not a supported PostgreSQL TLS mode")
DATABASES["default"]["OPTIONS"]["sslmode"] = sslmode
if os.getenv("POSTGRES_SSLROOTCERT"):
    DATABASES["default"]["OPTIONS"]["sslrootcert"] = os.environ["POSTGRES_SSLROOTCERT"]

AUTH_USER_MODEL = "accounts.User"
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation." + v}
    for v in [
        "UserAttributeSimilarityValidator",
        "MinimumLengthValidator",
        "CommonPasswordValidator",
        "NumericPasswordValidator",
    ]
]
LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True
STATIC_URL = "/static/"
STATIC_ROOT = Path(os.getenv("NOCTA_STATIC_ROOT") or str(BASE_DIR / "var/static"))
MEDIA_ROOT = Path(os.getenv("NOCTA_MEDIA_ROOT") or str(BASE_DIR / "var/media"))
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
CORS_ALLOWED_ORIGINS = env_list("CORS_ALLOWED_ORIGINS")
CORS_ALLOW_ALL_ORIGINS = False
CORS_ALLOW_CREDENTIALS = False
CORS_URLS_REGEX = r"^/api/.*$"
CSRF_TRUSTED_ORIGINS = env_list("CSRF_TRUSTED_ORIGINS")
validate_origins("CORS_ALLOWED_ORIGINS", CORS_ALLOWED_ORIGINS)
validate_origins("CSRF_TRUSTED_ORIGINS", CSRF_TRUSTED_ORIGINS)
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["apps.accounts.authentication.Authentication"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticatedOrReadOnly"],
    "DEFAULT_PAGINATION_CLASS": "nocta.api.Pagination",
    "PAGE_SIZE": 20,
    "NUM_PROXIES": env_int("NOCTA_NUM_PROXIES", 0),
    "DEFAULT_VERSIONING_CLASS": "rest_framework.versioning.URLPathVersioning",
    "DEFAULT_VERSION": "v1",
    "ALLOWED_VERSIONS": ["v1"],
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_FILTER_BACKENDS": [
        "django_filters.rest_framework.DjangoFilterBackend",
        "nocta.api.BoundedSearchFilter",
        "rest_framework.filters.OrderingFilter",
    ],
    "DEFAULT_THROTTLE_CLASSES": [
        "rest_framework.throttling.AnonRateThrottle",
        "rest_framework.throttling.UserRateThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": {
        "anon": "100/hour",
        "user": "2000/hour",
        "auth": "20/hour",
        "upload": "30/hour",
    },
    "EXCEPTION_HANDLER": "nocta.api.exception_handler",
}
SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(
        minutes=env_int("NOCTA_JWT_ACCESS_MINUTES", 10, minimum=1, maximum=15)
    ),
    "REFRESH_TOKEN_LIFETIME": timedelta(
        days=env_int("NOCTA_JWT_SESSION_DAYS", 7, minimum=1, maximum=30)
    ),
    "ALGORITHM": "HS256",
    "SIGNING_KEY": os.getenv("NOCTA_JWT_SIGNING_KEY") or SECRET_KEY,
    "ISSUER": "nocta",
    "AUDIENCE": "nocta-api",
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "CHECK_REVOKE_TOKEN": True,
}
if os.getenv("NOCTA_JWT_SIGNING_KEY") and (
    len(SIMPLE_JWT["SIGNING_KEY"]) < 32 or len(set(SIMPLE_JWT["SIGNING_KEY"])) < 5
):
    raise ImproperlyConfigured(
        "NOCTA_JWT_SIGNING_KEY must be a strong random key of at least 32 characters"
    )

SPECTACULAR_SETTINGS = {
    "TITLE": "NOCTA API",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "COMPONENT_SPLIT_REQUEST": True,
    "ENUM_NAME_OVERRIDES": {"TrackStatusEnum": [("draft", "draft"), ("published", "published")]},
}
EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
EMAIL_HOST = os.getenv("EMAIL_HOST", "localhost")
EMAIL_PORT = env_int("EMAIL_PORT", 587, minimum=1, maximum=65535)
EMAIL_HOST_USER = os.getenv("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.getenv("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = env_bool("EMAIL_USE_TLS", True)
DEFAULT_FROM_EMAIL = os.getenv("DEFAULT_FROM_EMAIL", "no-reply@localhost")
MAX_AUDIO_BYTES = env_int("NOCTA_MAX_AUDIO_BYTES", 104857600, minimum=1)
MAX_AUDIO_SECONDS = env_int("NOCTA_MAX_AUDIO_SECONDS", 3600, minimum=1)
DATA_UPLOAD_MAX_MEMORY_SIZE = MAX_AUDIO_BYTES + 1048576
FILE_UPLOAD_MAX_MEMORY_SIZE = 1048576
NOCTA_DELIVERY = os.getenv("NOCTA_DELIVERY", "local")
if NOCTA_DELIVERY not in {"local", "nginx"}:
    raise ImproperlyConfigured("NOCTA_DELIVERY must be local or nginx")
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"

CACHES = {
    "default": {"BACKEND": "django.core.cache.backends.db.DatabaseCache", "LOCATION": "nocta_cache"}
}

# Standard-library JSON logs deliberately omit messages, URLs and tracebacks:
# framework records can embed playback tickets or other credentials in them.
LOG_LEVEL = os.getenv("NOCTA_LOG_LEVEL", "INFO").upper()
if LOG_LEVEL not in {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}:
    raise ImproperlyConfigured("NOCTA_LOG_LEVEL is not a supported logging level")
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"safe_json": {"()": "nocta.observability.SafeJSONFormatter"}},
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "safe_json"}},
    "root": {"handlers": ["console"], "level": LOG_LEVEL},
    "loggers": {
        "django": {"handlers": ["console"], "level": LOG_LEVEL, "propagate": False},
        "django.server": {"handlers": ["console"], "level": LOG_LEVEL, "propagate": False},
    },
}

NOCTA_CHALLENGE_TTL_SECONDS = env_int(
    "NOCTA_CHALLENGE_TTL_SECONDS", 3600, minimum=60, maximum=86400
)
EMAIL_TIMEOUT = env_int("EMAIL_TIMEOUT", 5, minimum=1, maximum=30)
# Keep the existing shared auth budget; add operation and hashed-identity limits.

for scope, default in {
    "auth": "20/hour",
    "account_register": "10/hour",
    "account_login": "20/hour",
    "account_refresh": "120/hour",
    "account_reset": "5/hour",
    "account_verify": "5/hour",
    "account_security": "60/hour",
}.items():
    rate = os.getenv("NOCTA_RATE_" + scope.upper(), default)
    if not re.fullmatch(r"[1-9][0-9]*/(second|minute|hour|day)", rate):
        raise ImproperlyConfigured("Invalid account throttle rate for " + scope)
    REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"][scope] = rate

# M4 bounded media policy. Per-account quota_bytes remains administratively managed.
NOCTA_UPLOAD_TTL = env_int("NOCTA_UPLOAD_TTL", 3600, minimum=60)
NOCTA_MAX_UPLOADS = env_int("NOCTA_MAX_UPLOADS", 3, minimum=1)
NOCTA_MAX_PENDING_JOBS = env_int("NOCTA_MAX_PENDING_JOBS", 3, minimum=1)
NOCTA_PLAYBACK_TTL = env_int("NOCTA_PLAYBACK_TTL", 60, minimum=5, maximum=120)
NOCTA_WAVEFORM_PEAKS = env_int("NOCTA_WAVEFORM_PEAKS", 1000, minimum=10, maximum=4096)
NOCTA_AUDIO_BITRATE = env_int("NOCTA_AUDIO_BITRATE", 128000, minimum=64000, maximum=320000)
NOCTA_MEDIA_MEMORY = env_int("NOCTA_MEDIA_MEMORY", 536870912, minimum=268435456)
NOCTA_MEDIA_SCRATCH = env_int("NOCTA_MEDIA_SCRATCH", 268435456, minimum=1048576)
NOCTA_RETRY_BACKOFF = env_int("NOCTA_RETRY_BACKOFF", 5, maximum=300)
NOCTA_MEDIA_RETENTION = env_int("NOCTA_MEDIA_RETENTION", 86400, minimum=60)
NOCTA_ALLOWED_CODECS = env_list(
    "NOCTA_ALLOWED_CODECS",
    "mp3,aac,flac,vorbis,opus,pcm_s16le,pcm_s24le,pcm_s32le,pcm_f32le,pcm_f64le,pcm_u8",
)
for scope in ("upload", "media", "upload_complete", "media_retry", "playback_ticket"):
    rate = os.getenv("NOCTA_RATE_" + scope.upper(), "30/hour" if scope != "media" else "2000/hour")
    if not re.fullmatch(r"[1-9][0-9]*/(second|minute|hour|day)", rate):
        raise ImproperlyConfigured("Invalid media throttle rate for " + scope)
    REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"][scope] = rate

NOCTA_TRENDING_DAYS = env_int("NOCTA_TRENDING_DAYS", 7, minimum=1, maximum=30)
NOCTA_METRIC_RETENTION_DAYS = env_int("NOCTA_METRIC_RETENTION_DAYS", 90, minimum=30, maximum=365)
NOCTA_PLAYBACK_START_LIMIT = env_int("NOCTA_PLAYBACK_START_LIMIT", 60, minimum=1)
NOCTA_PLAYBACK_DAILY_LIMIT = env_int("NOCTA_PLAYBACK_DAILY_LIMIT", 200, minimum=1)
for scope, default in {"discovery": "120/minute", "playback_event": "120/hour"}.items():
    rate = os.getenv("NOCTA_RATE_" + scope.upper(), default)
    if not re.fullmatch(r"[1-9][0-9]*/(second|minute|hour|day)", rate):
        raise ImproperlyConfigured("Invalid discovery rate")
    REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"][scope] = rate

for scope, default in {
    "social_follow": "60/hour",
    "social_interaction": "120/hour",
    "social_comment": "60/hour",
    "social_notification": "300/hour",
    "social_read": "300/hour",
}.items():
    rate = os.getenv("NOCTA_RATE_" + scope.upper(), default)
    if not re.fullmatch(r"[1-9][0-9]*/(second|minute|hour|day)", rate):
        raise ImproperlyConfigured("Invalid social throttle rate")
    REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"][scope] = rate

# M7 staff step-up and intake budgets. No secrets belong in policy settings.
NOCTA_STAFF_MFA_SECONDS = env_int("NOCTA_STAFF_MFA_SECONDS", 300, minimum=30, maximum=600)
NOCTA_APPEAL_DAYS = env_int("NOCTA_APPEAL_DAYS", 30, minimum=1, maximum=365)
NOCTA_COPYRIGHT_DECLARATIONS = env_list("NOCTA_COPYRIGHT_DECLARATIONS", "authority,good_faith")
for scope, default in {"moderation": "30/hour", "staff_mfa": "5/minute"}.items():
    rate = os.getenv("NOCTA_RATE_" + scope.upper(), default)
    if not re.fullmatch(r"[1-9][0-9]*/(second|minute|hour|day)", rate):
        raise ImproperlyConfigured("Invalid moderation throttle rate")
    REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"][scope] = rate
SPECTACULAR_SETTINGS["ENUM_NAME_OVERRIDES"].update(
    {
        "ModerationCaseStateEnum": ["open", "investigating", "escalated", "resolved", "dismissed"],
        "ModerationCaseTransitionEnum": ["investigating", "escalated", "resolved", "dismissed"],
        "CopyrightStateEnum": [
            "submitted",
            "review",
            "information",
            "accepted",
            "rejected",
            "restricted",
            "resolved",
        ],
        "CopyrightDecisionEnum": ["review", "information", "accepted", "rejected", "resolved"],
        "AppealStateEnum": ["pending", "upheld", "reversed", "referred", "modified"],
        "AppealDecisionEnum": ["upheld", "reversed", "modified", "referred"],
        "RightsDecisionKindEnum": [
            ("reviewed", "Reviewed"),
            ("disputed", "Disputed"),
            ("revoked", "Revoked"),
            ("expired", "Expired"),
            ("resolved", "Resolved"),
        ],
    }
)

SPECTACULAR_SETTINGS["ENUM_NAME_OVERRIDES"]["ReportStatusEnum"] = [
    "open",
    "investigating",
    "resolved",
    "dismissed",
    "withdrawn",
]

NOCTA_COPYRIGHT_REQUIRED_FIELDS = env_list(
    "NOCTA_COPYRIGHT_REQUIRED_FIELDS",
    "contact_email,claimant_name,rights_holder,work,description,signature",
)
if not set(NOCTA_COPYRIGHT_REQUIRED_FIELDS) <= {
    "contact_email",
    "claimant_name",
    "rights_holder",
    "work",
    "description",
    "signature",
}:
    raise ImproperlyConfigured("Invalid copyright intake field policy")

# Browser clients need retry idempotency and response metadata without cookie grants.
from corsheaders.defaults import default_headers

CORS_ALLOW_HEADERS = (*default_headers, "idempotency-key")
CORS_EXPOSE_HEADERS = ["Content-Range", "Accept-Ranges", "ETag", "X-Request-ID", "Retry-After"]

# Private operations-command alert thresholds; no external alert destination implied.
NOCTA_BACKUP_STATUS_FILE = os.getenv("NOCTA_BACKUP_STATUS_FILE", "")
NOCTA_ALERT_FREE_BYTES = env_int("NOCTA_ALERT_FREE_BYTES", 1073741824, minimum=1)
NOCTA_ALERT_FREE_PERCENT = env_int("NOCTA_ALERT_FREE_PERCENT", 20, minimum=1, maximum=99)
NOCTA_ALERT_QUEUE_SECONDS = env_int("NOCTA_ALERT_QUEUE_SECONDS", 300, minimum=1)
NOCTA_ALERT_WORKER_SECONDS = env_int("NOCTA_ALERT_WORKER_SECONDS", 1200, minimum=30)
NOCTA_ALERT_FAILED_JOBS = env_int("NOCTA_ALERT_FAILED_JOBS", 5, minimum=1)
NOCTA_ALERT_MODERATION_CASES = env_int("NOCTA_ALERT_MODERATION_CASES", 100, minimum=1)
NOCTA_ALERT_BACKUP_SECONDS = env_int("NOCTA_ALERT_BACKUP_SECONDS", 90000, minimum=60)
SPECTACULAR_SETTINGS["POSTPROCESSING_HOOKS"] = [
    "drf_spectacular.hooks.postprocess_schema_enums",
    "nocta.schema.document_errors",
]

for name in ("gunicorn.error", "gunicorn.access"):
    LOGGING["loggers"][name] = {"handlers": ["console"], "level": LOG_LEVEL, "propagate": False}


# M13.5 provenance is independent of demo and external catalog capabilities.
NOCTA_DEMO_MODE = env_bool("NOCTA_DEMO_MODE")
NOCTA_EXTERNAL_CATALOG_ENABLED = env_bool("NOCTA_EXTERNAL_CATALOG_ENABLED")
NOCTA_LABEL_CATALOG_ENABLED = env_bool("NOCTA_LABEL_CATALOG_ENABLED")
NOCTA_ROYALTY_REPORTING_ENABLED = env_bool("NOCTA_ROYALTY_REPORTING_ENABLED")
NOCTA_COMMERCIAL_LICENSING_ENABLED = env_bool("NOCTA_COMMERCIAL_LICENSING_ENABLED")
if any(
    (
        NOCTA_DEMO_MODE,
        NOCTA_EXTERNAL_CATALOG_ENABLED,
        NOCTA_LABEL_CATALOG_ENABLED,
        NOCTA_ROYALTY_REPORTING_ENABLED,
        NOCTA_COMMERCIAL_LICENSING_ENABLED,
    )
):
    raise ImproperlyConfigured("M13.5 demo and external catalog capabilities are disabled")
