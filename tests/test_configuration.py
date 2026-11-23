"""Configuration tests use isolated processes to avoid cached Django settings."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from django.core.exceptions import ImproperlyConfigured

from nocta.config import env_bool, env_int, load_local_env
from scripts.init_env import create_env

ROOT = Path(__file__).resolve().parents[1]


def settings_process(module, changes=None, script=None):
    env = {
        k: v
        for k, v in os.environ.items()
        if not k.startswith(("DJANGO_", "POSTGRES_", "NOCTA_", "CORS_", "CSRF_", "EMAIL_"))
    }
    env.update(
        DJANGO_SETTINGS_MODULE=module,
        DJANGO_SECRET_KEY="foundation-test-only-never-deploy-" * 3,
        DJANGO_ALLOWED_HOSTS="api.example.com",
        POSTGRES_DB="nocta",
        POSTGRES_USER="nocta",
        POSTGRES_HOST="127.0.0.1",
        POSTGRES_PASSWORD="configuration-test-only",
        NOCTA_DELIVERY="nginx",
    )
    env.update(changes or {})
    return subprocess.run(
        [sys.executable, "-c", script or "import django; django.setup()"],
        cwd=ROOT,
        env=env,
        text=True,
        capture_output=True,
        timeout=30,
    )


def test_local_env_quotes_comments_precedence_and_no_execution(tmp_path, monkeypatch):
    path = tmp_path / ".env"
    for name in ("FOUNDATION_LOCAL", "FOUNDATION_EMPTY", "FOUNDATION_LITERAL"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("FOUNDATION_EXTERNAL", "injected")
    path.write_text(
        '# comment\nexport FOUNDATION_LOCAL="value with # spaces"\n'
        "FOUNDATION_EMPTY=\nFOUNDATION_EXTERNAL=file\n"
        "FOUNDATION_LITERAL='$(echo should-not-run)${HOME}' # comment\n"
    )
    load_local_env(path)
    assert os.environ["FOUNDATION_LOCAL"] == "value with # spaces"
    assert os.environ["FOUNDATION_EMPTY"] == ""
    assert os.environ["FOUNDATION_EXTERNAL"] == "injected"
    assert os.environ["FOUNDATION_LITERAL"] == "$(echo should-not-run)${HOME}"
    load_local_env(tmp_path / "absent")


@pytest.mark.parametrize(
    "bad_line", ["not-an-entry", 'KEY="unterminated', "KEY=a b", "KEY=x\nKEY=y"]
)
def test_invalid_local_env_is_atomic_and_redacted(tmp_path, monkeypatch, bad_line):
    monkeypatch.delenv("FOUNDATION_PARTIAL", raising=False)
    path = tmp_path / ".env"
    path.write_text("FOUNDATION_PARTIAL=secret-value\n" + bad_line)
    with pytest.raises(ImproperlyConfigured) as error:
        load_local_env(path)
    assert "FOUNDATION_PARTIAL" not in os.environ
    assert "secret-value" not in str(error.value)
    assert "line" in str(error.value)


def test_generated_env_is_private_and_repeatable(tmp_path):
    path = tmp_path / ".env"
    assert create_env(path)
    first = path.read_bytes()
    assert path.stat().st_mode & 0o777 == 0o600
    assert not create_env(path)
    assert path.read_bytes() == first
    assert b"DJANGO_SECRET_KEY=" in first and b"POSTGRES_PASSWORD=" in first


@pytest.mark.parametrize("value,expected", [("true", True), ("0", False), (" YES ", True)])
def test_boolean_configuration(monkeypatch, value, expected):
    monkeypatch.setenv("FOUNDATION_BOOL", value)
    assert env_bool("FOUNDATION_BOOL") is expected


def test_invalid_typed_values_are_redacted(monkeypatch):
    monkeypatch.setenv("FOUNDATION_BOOL", "private-invalid-value")
    monkeypatch.setenv("FOUNDATION_INT", "private-invalid-value")
    for reader, name in [(env_bool, "FOUNDATION_BOOL"), (env_int, "FOUNDATION_INT")]:
        with pytest.raises(ImproperlyConfigured) as error:
            reader(name, 0)
        assert "private-invalid-value" not in str(error.value)


@pytest.mark.parametrize(
    "changes,expected",
    [
        ({"DJANGO_SECRET_KEY": ""}, "DJANGO_SECRET_KEY"),
        ({"DJANGO_SECRET_KEY": "short"}, "DJANGO_SECRET_KEY"),
        ({"DJANGO_SECRET_KEY": "x" * 80}, "DJANGO_SECRET_KEY"),
        ({"DJANGO_ALLOWED_HOSTS": ""}, "DJANGO_ALLOWED_HOSTS"),
        ({"DJANGO_ALLOWED_HOSTS": "*"}, "DJANGO_ALLOWED_HOSTS"),
        ({"DJANGO_ALLOWED_HOSTS": "https://api.example.com"}, "DJANGO_ALLOWED_HOSTS"),
        ({"POSTGRES_PASSWORD": ""}, "POSTGRES_PASSWORD"),
        ({"POSTGRES_HOST": ""}, "POSTGRES_HOST"),
        ({"POSTGRES_PORT": "0"}, "POSTGRES_PORT"),
        ({"POSTGRES_CONNECT_TIMEOUT": "bad"}, "POSTGRES_CONNECT_TIMEOUT"),
        ({"POSTGRES_CONN_MAX_AGE": "-1"}, "POSTGRES_CONN_MAX_AGE"),
        ({"POSTGRES_SSLMODE": "insecure"}, "POSTGRES_SSLMODE"),
        ({"NOCTA_DELIVERY": "local"}, "NOCTA_DELIVERY"),
        ({"NOCTA_DELIVERY": "unknown"}, "NOCTA_DELIVERY"),
        ({"NOCTA_TRUST_PROXY": "maybe"}, "NOCTA_TRUST_PROXY"),
        ({"CORS_ALLOWED_ORIGINS": "*"}, "CORS_ALLOWED_ORIGINS"),
        ({"CORS_ALLOWED_ORIGINS": "http://client.example.com"}, "CORS_ALLOWED_ORIGINS"),
        ({"CORS_ALLOWED_ORIGINS": "https://client.example.com/path"}, "CORS_ALLOWED_ORIGINS"),
        ({"CSRF_TRUSTED_ORIGINS": "http://client.example.com"}, "CSRF_TRUSTED_ORIGINS"),
        ({"EMAIL_PORT": ""}, "EMAIL_PORT"),
        ({"NOCTA_MAX_AUDIO_BYTES": "-1"}, "NOCTA_MAX_AUDIO_BYTES"),
        ({"NOCTA_LOG_LEVEL": "unknown"}, "NOCTA_LOG_LEVEL"),
    ],
)
def test_production_rejects_invalid_configuration(changes, expected):
    process = settings_process("nocta.settings.production", changes)
    assert process.returncode != 0
    assert "ImproperlyConfigured" in process.stderr
    assert expected in process.stderr


SNAPSHOT = """
import json, django
from django.conf import settings as s
django.setup()
db = s.DATABASES['default']
print(json.dumps({
 'debug': s.DEBUG, 'hosts': s.ALLOWED_HOSTS,
 'secure_session': s.SESSION_COOKIE_SECURE, 'secure_csrf': s.CSRF_COOKIE_SECURE,
 'redirect': s.SECURE_SSL_REDIRECT, 'proxy': getattr(s,'SECURE_PROXY_SSL_HEADER',None),
 'cors': s.CORS_ALLOWED_ORIGINS, 'wildcard': s.CORS_ALLOW_ALL_ORIGINS,
 'credentials': s.CORS_ALLOW_CREDENTIALS, 'engine': db['ENGINE'],
 'conn_age': db['CONN_MAX_AGE'], 'health_checks': db['CONN_HEALTH_CHECKS'],
 'atomic_requests': db['ATOMIC_REQUESTS'], 'options': db['OPTIONS'],
 'timezone': s.TIME_ZONE, 'i18n': s.USE_I18N, 'tz': s.USE_TZ,
 'email_backend': s.EMAIL_BACKEND, 'media': str(s.MEDIA_ROOT), 'static': str(s.STATIC_ROOT),
 'password_hashers': s.PASSWORD_HASHERS, 'has_secret': bool(s.SECRET_KEY)
}))
"""


def test_production_defaults_are_restrictive_and_env_driven(tmp_path):
    process = settings_process(
        "nocta.settings.production",
        {
            "DJANGO_DEBUG": "true",  # Must not enable production DEBUG.
            "DJANGO_ALLOWED_HOSTS": " api.example.com, , files.example.com ",
            "CORS_ALLOWED_ORIGINS": "https://client.example.com",
            "POSTGRES_SSLMODE": "verify-full",
            "POSTGRES_SSLROOTCERT": "/etc/ssl/certs/ca-certificates.crt",
            "POSTGRES_CONN_MAX_AGE": "15",
            "NOCTA_MEDIA_ROOT": str(tmp_path / "media"),
            "NOCTA_STATIC_ROOT": str(tmp_path / "static"),
        },
        SNAPSHOT,
    )
    assert process.returncode == 0, process.stderr
    data = json.loads(process.stdout)
    assert not data["debug"] and data["redirect"]
    assert data["secure_csrf"] and data["secure_session"]
    assert data["proxy"] is None
    assert data["hosts"] == ["api.example.com", "files.example.com"]
    assert data["cors"] == ["https://client.example.com"]
    assert not data["wildcard"] and not data["credentials"]
    assert data["engine"] == "django.db.backends.postgresql"
    assert data["options"]["connect_timeout"] == 5
    assert data["options"]["sslmode"] == "verify-full"
    assert data["conn_age"] == 15 and data["health_checks"]
    assert not data["atomic_requests"]
    assert data["media"] == str(tmp_path / "media")
    assert data["static"] == str(tmp_path / "static")
    assert data["timezone"] == "UTC" and data["i18n"] and data["tz"]
    assert not any("MD5" in hasher for hasher in data["password_hashers"])


def test_proxy_trust_requires_explicit_opt_in():
    process = settings_process("nocta.settings.production", {"NOCTA_TRUST_PROXY": "1"}, SNAPSHOT)
    assert process.returncode == 0, process.stderr
    assert json.loads(process.stdout)["proxy"] == ["HTTP_X_FORWARDED_PROTO", "https"]


def test_development_and_test_settings_remain_separate():
    dev = settings_process("nocta.settings.development", script=SNAPSHOT)
    test = settings_process("nocta.settings.test", script=SNAPSHOT)
    assert dev.returncode == test.returncode == 0
    dev_data, test_data = json.loads(dev.stdout), json.loads(test.stdout)
    assert dev_data["debug"] and "console" in dev_data["email_backend"]
    assert not test_data["debug"] and "locmem" in test_data["email_backend"]
    assert test_data["conn_age"] == 0
    assert any("MD5" in hasher for hasher in test_data["password_hashers"])


def test_production_does_not_load_development_env_file():
    # A local .env exists in development, but cannot rescue a missing prod secret.
    process = settings_process("nocta.settings.production", {"DJANGO_SECRET_KEY": ""})
    assert process.returncode != 0 and "DJANGO_SECRET_KEY is required" in process.stderr


@pytest.mark.parametrize("entrypoint", ["nocta.wsgi", "nocta.asgi"])
def test_application_entrypoints_initialize(entrypoint):
    process = settings_process(
        "nocta.settings.production",
        script=f"from {entrypoint} import application; assert callable(application)",
    )
    assert process.returncode == 0, process.stderr


@pytest.mark.parametrize(
    "flag",
    [
        "NOCTA_DEMO_MODE",
        "NOCTA_EXTERNAL_CATALOG_ENABLED",
        "NOCTA_LABEL_CATALOG_ENABLED",
        "NOCTA_ROYALTY_REPORTING_ENABLED",
        "NOCTA_COMMERCIAL_LICENSING_ENABLED",
    ],
)
def test_provenance_excludes_demo_and_commercial_flags(flag):
    assert settings_process("nocta.settings.test", {flag: "false"}).returncode == 0
    enabled = settings_process("nocta.settings.test", {flag: "true"})
    assert enabled.returncode != 0
    assert "M13.5 demo and external catalog capabilities are disabled" in enabled.stderr
    malformed = settings_process("nocta.settings.test", {flag: "broken"})
    assert malformed.returncode != 0 and f"{flag} must be a boolean" in malformed.stderr
