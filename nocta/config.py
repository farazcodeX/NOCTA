"""Small, strict configuration helpers; never evaluate shell or expand secrets."""

import os
import re
import shlex
from pathlib import Path
from urllib.parse import urlsplit

from django.core.exceptions import ImproperlyConfigured


def load_local_env(path):
    """Development only: KEY=value, optional export, quotes and comments.

    Existing process variables win. Parse the whole file before applying it so a
    malformed line cannot partially configure the process. No interpolation.
    """
    path = Path(path)
    if not path.exists():
        return
    values = {}
    for number, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        match = re.fullmatch(r"(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=(.*)", line)
        try:
            if not match:
                raise ValueError
            key, raw = match.groups()
            tokens = shlex.split(raw, comments=True, posix=True)
            if len(tokens) > 1 or key in values:
                raise ValueError
            values[key] = tokens[0] if tokens else ""
        except ValueError:
            # Include location, never the line or its potentially secret value.
            raise ImproperlyConfigured(
                f"Invalid local environment entry on line {number}"
            ) from None
    for key, value in values.items():
        os.environ.setdefault(key, value)


def env_int(name, default, *, minimum=0, maximum=None):
    try:
        value = int(os.environ.get(name, str(default)))
        if value < minimum or (maximum is not None and value > maximum):
            raise ValueError
        return value
    except ValueError:
        raise ImproperlyConfigured(f"{name} must be an integer within its allowed range") from None


def env_bool(name, default=False):
    value = os.environ.get(name, str(default)).lower().strip()
    if value in {"1", "true", "yes", "on"}:
        return True
    if value in {"0", "false", "no", "off"}:
        return False
    raise ImproperlyConfigured(f"{name} must be a boolean")


def env_list(name, default=""):
    return [item.strip() for item in os.environ.get(name, default).split(",") if item.strip()]


def validate_origins(name, origins, *, https_only=False):
    for origin in origins:
        try:
            parsed = urlsplit(origin)
            valid = (
                parsed.scheme in ({"https"} if https_only else {"http", "https"})
                and parsed.hostname
                and not parsed.username
                and not parsed.password
                and not parsed.path
                and not parsed.query
                and not parsed.fragment
                and "*" not in parsed.netloc
            )
            parsed.port  # Reject malformed ports as well as malformed hosts.
        except ValueError:
            valid = False
        if not valid:
            raise ImproperlyConfigured(f"{name} must contain explicit origins without paths")
