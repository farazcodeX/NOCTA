from pathlib import Path

from nocta.config import load_local_env

# Only development reads a local file. Production/test use injected variables.
load_local_env(Path(__file__).resolve().parents[2] / ".env")

from .base import *

DEBUG = True
EMAIL_BACKEND = "django.core.mail.backends.filebased.EmailBackend"
EMAIL_FILE_PATH = BASE_DIR / "var" / "mail"
