import io
import json
import logging
import re
from pathlib import Path

import pytest
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.management import call_command
from django.db import OperationalError, connection
from django.db.migrations.executor import MigrationExecutor
from django.test import Client, RequestFactory, override_settings
from django.urls import path, resolve
from rest_framework.exceptions import ValidationError
from rest_framework.test import APIClient, APIRequestFactory
from rest_framework.versioning import URLPathVersioning

from nocta.api import exception_handler
from nocta.observability import SafeJSONFormatter


# Dedicated URLconf for framework-level exception testing, not product routes.
def unexpected_error(request):
    raise RuntimeError("private-password-and-ticket")


urlpatterns = [path("api/v1/foundation-error/", unexpected_error)]
handler500 = "nocta.errors.server_error"


def test_liveness_has_no_database_auth_or_cache_dependency():
    # No django_db mark: any database query would fail this test.
    response = APIClient().get("/api/v1/health/live/", HTTP_AUTHORIZATION="Bearer invalid")
    assert response.status_code == 200
    assert response.json() == {"service": "NOCTA", "status": "ok"}
    assert response["Cache-Control"] == "no-store"
    assert re.fullmatch(r"[0-9a-f]{32}", response["X-Request-ID"])


def test_database_failure_is_sanitized_and_not_throttled(monkeypatch):
    def failed_cursor():
        raise OperationalError("password=private-password-and-ticket host=internal")

    monkeypatch.setattr("nocta.health.connection.cursor", failed_cursor)
    response = APIClient().get("/api/v1/health/")
    assert response.status_code == 503
    assert response.json() == {"service": "NOCTA", "status": "unavailable"}
    assert b"password" not in response.content
    assert response["Cache-Control"] == "no-store"


@pytest.mark.django_db
def test_readiness_requires_database_and_private_media_directory(tmp_path, settings):
    settings.MEDIA_ROOT = tmp_path / "missing-media"
    client = APIClient()
    assert client.get("/api/v1/health/ready/").status_code == 503
    assert not settings.MEDIA_ROOT.exists()  # Probe does not provision storage.
    settings.MEDIA_ROOT.mkdir()
    response = client.get("/api/v1/health/ready/")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


@pytest.mark.django_db(transaction=True)
def test_real_postgresql_connection_and_migration_graph():
    assert connection.vendor == "postgresql"
    assert connection.get_autocommit()
    with connection.cursor() as cursor:
        cursor.execute("SELECT current_setting('transaction_isolation'), version()")
        isolation, version = cursor.fetchone()
    assert isolation == "read committed"
    assert "PostgreSQL" in version
    executor = MigrationExecutor(connection)
    assert executor.migration_plan(executor.loader.graph.leaf_nodes()) == []
    call_command("makemigrations", check=True, dry_run=True, stdout=io.StringIO())
    assert get_user_model()._meta.label == "accounts.User"
    from apps.catalog.models import Track

    assert Track._meta.get_field("owner").remote_field.model is get_user_model()


@pytest.mark.django_db(transaction=True)
def test_database_cache_initialization_is_repeatable(settings):
    settings.CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.db.DatabaseCache",
            "LOCATION": "foundation_cache_test",
        }
    }
    call_command("createcachetable", stdout=io.StringIO())
    cache.set("foundation-ready", "preserve", timeout=60)
    call_command("createcachetable", stdout=io.StringIO())
    assert cache.get("foundation-ready") == "preserve"


@pytest.mark.django_db
def test_pagination_defaults_cap_and_visibility():
    User = get_user_model()
    User.objects.bulk_create(
        [User(username=f"page{i:03}", email=f"page{i}@example.com") for i in range(105)]
        + [User(username="hidden", email="hidden@example.com", private=True)]
    )
    client = APIClient()
    page = client.get("/api/v1/users/").json()
    assert set(page) == {"count", "next", "previous", "results"}
    assert page["count"] == 105 and len(page["results"]) == 20 and page["next"]
    capped = client.get("/api/v1/users/?page_size=999").json()
    assert len(capped["results"]) == 100 and capped["count"] == 105
    assert all("email" not in profile for profile in capped["results"])


@pytest.mark.django_db
def test_api_errors_and_versions_remain_compatible():
    client = APIClient()
    assert URLPathVersioning().determine_version(APIRequestFactory().get("/")) == "v1"
    for path_, status in [("/api/v1/me/", 401), ("/api/v1/users/?page=999", 404)]:
        response = client.get(path_)
        assert response.status_code == status
        assert set(response.json()["error"]) == {"code", "message", "details"}
    response = client.get("/api/v1/tracks/?search=" + "x" * 201)
    assert response.status_code == 400 and "error" in response.json()
    assert client.post("/api/v1/health/live/").status_code == 405
    assert client.get("/api/v2/health/live/").status_code == 404


def test_validation_error_envelope_preserves_field_details():
    for error in [
        ValidationError({"title": ["Required"]}),
        DjangoValidationError({"title": "Required"}),
    ]:
        response = exception_handler(error, {})
        assert response.status_code == 400
        assert "title" in response.data["error"]["details"]


def test_framework_api_404_is_json(settings):
    settings.DEBUG = False
    response = Client().get("/api/v1/not-a-route/")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


@override_settings(ROOT_URLCONF=__name__, DEBUG=False)
def test_unexpected_api_error_is_generic_and_json():
    response = Client(raise_request_exception=False).get("/api/v1/foundation-error/")
    assert response.status_code == 500
    assert response.json() == {
        "error": {"code": "server_error", "message": "Request failed", "details": {}}
    }
    assert b"private-password" not in response.content


@pytest.mark.parametrize(
    "origin,allowed", [("https://client.example.com", True), ("https://evil.example.com", False)]
)
def test_cors_is_explicit_without_cookie_credentials(settings, origin, allowed):
    settings.CORS_ALLOWED_ORIGINS = ["https://client.example.com"]
    response = APIClient().options(
        "/api/v1/health/live/",
        HTTP_ORIGIN=origin,
        HTTP_ACCESS_CONTROL_REQUEST_METHOD="GET",
        HTTP_ACCESS_CONTROL_REQUEST_HEADERS="authorization,content-type",
    )
    assert response.status_code == 200
    assert ("Access-Control-Allow-Origin" in response) is allowed
    if allowed:
        assert response["Access-Control-Allow-Origin"] == origin
    assert "Access-Control-Allow-Credentials" not in response
    admin = APIClient().options(
        "/admin/login/", HTTP_ORIGIN=origin, HTTP_ACCESS_CONTROL_REQUEST_METHOD="GET"
    )
    assert "Access-Control-Allow-Origin" not in admin


def test_correlation_and_log_formatter_do_not_leak_request_data(caplog):
    client = APIClient()
    with caplog.at_level(logging.INFO, logger="nocta.request"):
        response = client.get(
            "/api/v1/health/live/?ticket=private-ticket", HTTP_X_REQUEST_ID="untrusted-value"
        )
    assert response["X-Request-ID"] != "untrusted-value"
    record = next(r for r in caplog.records if r.name == "nocta.request")
    data = json.loads(SafeJSONFormatter().format(record))
    assert data["request_id"] == response["X-Request-ID"]
    assert data["status_code"] == 200 and data["duration_ms"] >= 0
    error_record = logging.LogRecord(
        "django.request", logging.ERROR, "", 1, "private-password %s", ("private-ticket",), None
    )
    error_record.request = RequestFactory().get("/?ticket=private-ticket")
    rendered = SafeJSONFormatter().format(error_record)
    assert "private-password" not in rendered and "private-ticket" not in rendered


def test_existing_documented_routes_and_methods_resolve():
    text = (Path(__file__).resolve().parents[1] / "docs/API_SPECIFICATION.md").read_text()
    checked = 0
    for line in text.splitlines():
        if not line.startswith("| E |"):
            continue
        _, method, endpoint, *_ = [v.strip() for v in line.strip("|").split("|")]
        endpoint = endpoint.replace("{username}", "artist")
        endpoint = re.sub(r"\{[^}]+\}", "00000000-0000-4000-8000-000000000001", endpoint)
        match = resolve("/api/v1/" + endpoint)
        actions = getattr(match.func, "actions", None)
        cls = getattr(match.func, "cls", None) or getattr(match.func, "view_class", None)
        handlers = actions if actions else cls
        supported = (method.lower() in handlers) if actions else hasattr(handlers, method.lower())
        assert supported or (
            method == "HEAD" and ("get" in actions if actions else hasattr(cls, "get"))
        )
        checked += 1
    assert checked == 68
