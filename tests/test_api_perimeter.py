import io
import wave
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier

import pytest
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile, TemporaryUploadedFile
from django.core.management import call_command
from django.db import close_old_connections, connection
from django.db.migrations.executor import MigrationExecutor
from django.http import HttpResponse
from django.test import RequestFactory
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts import throttles
from apps.accounts.models import AccountChallenge, ApiRateBucket
from apps.audio import uploads
from nocta.parsers import BoundedFormParser, BoundedJSONParser, RequestBodyTooLarge
from nocta.perimeter import TrustedProxyMiddleware, resolve_client, trusted_proxy_networks

BASE = "/api/v1/"


@pytest.mark.parametrize(
    ("peer", "headers", "expected"),
    [
        ("192.0.2.3", "", ("192.0.2.3", False)),
        ("192.0.2.3", "198.51.100.8", ("192.0.2.3", False)),
        ("10.0.0.2", "", ("10.0.0.2", False)),
        ("10.0.0.2", "198.51.100.8", ("198.51.100.8", True)),
        ("10.0.0.2", "192.0.2.9, 198.51.100.8, 10.0.0.3", ("198.51.100.8", True)),
        ("::ffff:10.0.0.2", "::ffff:198.51.100.8", ("198.51.100.8", True)),
        ("2001:db8::2", "2001:0db8:0::a", ("2001:db8::a", True)),
        ("10.0.0.2", "198.51.100.8, ,10.0.0.3", ("10.0.0.2", False)),
        ("10.0.0.2", "host.example,10.0.0.3", ("10.0.0.2", False)),
        ("10.0.0.2", "198.51.100.8:8080", ("10.0.0.2", False)),
        ("10.0.0.2", "198.51.100.8,::ffff:198.51.100.8", ("10.0.0.2", False)),
        ("10.0.0.2", "10.0.0.2", ("10.0.0.2", False)),
        ("10.0.0.2", "10.0.0.3", ("10.0.0.2", False)),
        ("", "198.51.100.8", ("unknown", False)),
    ],
)
def test_trust_chain_resolution(peer, headers, expected):
    networks = trusted_proxy_networks(["10.0.0.2", "10.0.0.3", "2001:db8::2"])
    assert resolve_client(peer, headers, networks) == expected
    assert resolve_client("10.0.0.2", headers, ()) == ("10.0.0.2", False)


@pytest.mark.parametrize(
    ("peer", "headers", "source", "secure"),
    [
        ("192.0.2.3", {}, "192.0.2.3", False),
        ("10.0.0.2", {}, "198.51.100.8", True),
        ("10.0.0.2", {"HTTP_FORWARDED": "for=198.51.100.9"}, "10.0.0.2", False),
        ("10.0.0.2", {"HTTP_X_REAL_IP": "198.51.100.9"}, "10.0.0.2", False),
        ("10.0.0.2", {"HTTP_X_FORWARDED_PROTO": "https,http"}, "198.51.100.8", False),
    ],
)
def test_only_validated_metadata_survives_before_django_security(
    settings, peer, headers, source, secure
):
    settings.NOCTA_TRUSTED_PROXIES = trusted_proxy_networks(["10.0.0.2"])
    settings.SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    metadata = {
        "REMOTE_ADDR": peer,
        "HTTP_X_FORWARDED_FOR": "198.51.100.8",
        "HTTP_X_FORWARDED_PROTO": "https",
        **headers,
    }
    request = RequestFactory().get(BASE + "me/", **metadata)
    assert TrustedProxyMiddleware(lambda _: HttpResponse())(request).status_code == 200
    assert request.nocta_peer == peer and request.META["REMOTE_ADDR"] == source
    assert request.is_secure() is secure
    assert "HTTP_X_FORWARDED_FOR" not in request.META
    assert "HTTP_X_REAL_IP" not in request.META and "HTTP_FORWARDED" not in request.META


@pytest.mark.django_db
def test_security_middleware_redirects_forged_direct_https(settings):
    settings.SECURE_SSL_REDIRECT = True
    settings.SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    settings.NOCTA_TRUSTED_PROXIES = trusted_proxy_networks(["10.0.0.2"])
    settings.SECURE_REFERRER_POLICY = "no-referrer"
    client = APIClient()
    headers = {"HTTP_X_FORWARDED_PROTO": "https", "HTTP_X_FORWARDED_FOR": "198.51.100.8"}
    assert client.get(BASE + "health/live/", REMOTE_ADDR="192.0.2.3", **headers).status_code == 301
    response = client.get(BASE + "health/live/", REMOTE_ADDR="10.0.0.2", **headers)
    assert response.status_code == 200
    assert response["X-Content-Type-Options"] == "nosniff"
    assert response["Referrer-Policy"] == "no-referrer" and response["X-Frame-Options"] == "DENY"


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize(
    ("operation", "sources", "identities", "limit", "accepted", "success"),
    [
        ("login", [0] * 8, [0] * 8, 3, 3, 401),
        ("login", [0, 0, 1, 1, 2, 2, 3, 3], [0] * 8, 1, 4, 401),
        ("login", [0] * 8, list(range(8)), 3, 3, 401),
        ("password-reset", list(range(8)), [0] * 8, 2, 2, 202),
        ("verification/resend", list(range(8)), [0] * 8, 2, 2, 202),
    ],
)
def test_exact_http_admission_on_independent_postgresql_connections(
    monkeypatch, operation, sources, identities, limit, accepted, success
):
    scope = {"login": "login", "password-reset": "reset", "verification/resend": "verify"}[
        operation
    ]
    monkeypatch.setattr(
        throttles.AccountOperationThrottle,
        "THROTTLE_RATES",
        {**throttles.AccountOperationThrottle.THROTTLE_RATES, f"account_{scope}": f"{limit}/hour"},
    )
    if operation != "login":
        get_user_model().objects.create_user(username="fixture", email="fixture0@example.test")
    barrier = Barrier(8, timeout=15)

    def send(index):
        close_old_connections()
        try:
            connection.ensure_connection()
            pid = connection.connection.info.backend_pid
            barrier.wait()
            payload = (
                {"username": f"fixture{identities[index]}", "password": "synthetic-incorrect"}
                if operation == "login"
                else {"email": f"fixture{identities[index]}@example.test"}
            )
            response = APIClient().post(
                BASE + f"auth/{operation}/",
                payload,
                format="json",
                REMOTE_ADDR=f"192.0.2.{sources[index] + 1}",
                HTTP_X_FORWARDED_FOR=f"198.51.100.{index + 1}",
            )
            return pid, response.status_code, response.headers.get("Retry-After")
        finally:
            close_old_connections()

    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(send, range(8)))
    assert len({pid for pid, _, _ in results}) == 8
    assert Counter(status for _, status, _ in results) == {success: accepted, 429: 8 - accepted}
    assert all(1 <= int(wait) <= 3600 for _, status, wait in results if status == 429)
    keys = list(ApiRateBucket.objects.values_list("key", flat=True))
    assert keys and all(len(key) == 64 and int(key, 16) >= 0 for key in keys)
    if operation != "login":
        assert AccountChallenge.objects.count() == 1


@pytest.mark.django_db
def test_expiry_pruning_does_not_remove_active_buckets():
    expired = timezone.now() - timedelta(seconds=1)
    ApiRateBucket.objects.bulk_create(
        [ApiRateBucket(key=str(i) * 64, hits=1, expires_at=expired) for i in range(2)]
        + [ApiRateBucket(key="a" * 64, hits=1, expires_at=timezone.now() + timedelta(hours=1))]
    )
    output = io.StringIO()
    call_command("prune_api_rate_buckets", limit=1, stdout=output)
    assert output.getvalue().strip() == "1"
    assert ApiRateBucket.objects.filter(key="a" * 64).exists()
    assert ApiRateBucket.objects.count() == 2


@pytest.mark.django_db
def test_limiter_storage_failure_is_generic_and_preserves_unrelated_reads(monkeypatch, caplog):
    monkeypatch.setattr(
        throttles,
        "_ADMIT",
        throttles._ADMIT.replace("accounts_apiratebucket", "fixture_missing_rate_bucket"),
    )
    user = get_user_model().objects.create_user(username="fixture", email="fixture@example.test")
    client = APIClient()
    result = client.post(BASE + "auth/password-reset/", {"email": user.email}, format="json")
    assert result.status_code == 503
    assert result.json()["error"]["code"] == "account_service_unavailable"
    assert "fixture_missing_rate_bucket" not in str(result.data)
    assert user.email not in caplog.text
    assert not AccountChallenge.objects.exists()
    assert client.get(BASE + "health/live/").status_code == 200


@pytest.mark.django_db(transaction=True)
def test_rate_bucket_migration_is_additive():
    executor = MigrationExecutor(connection)
    before = ("accounts", "0003_accountemaildelivery")
    after = ("accounts", "0004_api_rate_bucket")
    latest = executor.loader.graph.leaf_nodes()
    try:
        executor.migrate([before])
        old_user = executor.loader.project_state([before]).apps.get_model("accounts", "User")
        user = old_user.objects.create(username="migration-fixture", email="migration@example.test")
        assert "accounts_apiratebucket" not in connection.introspection.table_names()
        MigrationExecutor(connection).migrate([after])
        assert get_user_model().objects.filter(pk=user.pk).exists()
        assert not ApiRateBucket.objects.exists()
    finally:
        MigrationExecutor(connection).migrate(latest)


@pytest.mark.parametrize("parser", [BoundedJSONParser, BoundedFormParser])
def test_api_parsers_read_only_one_byte_past_bound(settings, parser):
    settings.DATA_UPLOAD_MAX_MEMORY_SIZE = 8
    body = io.BytesIO(b"0" * 24)
    with pytest.raises(RequestBodyTooLarge):
        parser().parse(body)
    assert body.tell() == 9


@pytest.mark.django_db
def test_oversized_auth_json_returns_generic_413_without_debit(settings):
    settings.DATA_UPLOAD_MAX_MEMORY_SIZE = 128
    response = APIClient().post(
        BASE + "auth/password-reset/",
        {"email": "fixture@example.test", "unused": "x" * 256},
        format="json",
    )
    assert response.status_code == 413 and response["Cache-Control"] == "no-store"
    assert response.json()["error"]["code"] == "request_too_large"
    assert not ApiRateBucket.objects.exists() and not AccountChallenge.objects.exists()


@pytest.mark.django_db
def test_large_audio_multipart_uses_disk_and_preserves_upload(tmp_path, settings, monkeypatch):
    settings.MEDIA_ROOT = tmp_path / "media"
    settings.FILE_UPLOAD_TEMP_DIR = str(tmp_path)
    assert settings.DATA_UPLOAD_MAX_MEMORY_SIZE == 1048576
    from apps.catalog.models import Track

    owner = get_user_model().objects.create_user(
        username="fixture", email="fixture@example.test", verified=True
    )
    track = Track.objects.create(owner=owner, title="Synthetic PCM")
    sample = io.BytesIO()
    with wave.open(sample, "wb") as stream:
        stream.setparams((1, 2, 44100, 0, "NONE", "not compressed"))
        stream.writeframes(b"\0\0" * 550000)
    data = sample.getvalue()
    assert len(data) > settings.DATA_UPLOAD_MAX_MEMORY_SIZE
    original_receive = uploads.receive
    received = []

    def observe(user, pk, file):
        assert isinstance(file, TemporaryUploadedFile)
        received.append(file.size)
        return original_receive(user, pk, file)

    monkeypatch.setattr(uploads, "receive", observe)
    client = APIClient()
    client.force_authenticate(owner)
    result = client.post(
        BASE + f"tracks/{track.pk}/uploads/", {"expected_bytes": len(data)}, format="json"
    )
    assert result.status_code == 201
    result = client.put(
        BASE + f"uploads/{result.data['id']}/content/",
        {"file": SimpleUploadedFile("fixture.wav", data)},
        format="multipart",
    )
    assert result.status_code == 200 and received == [len(data)]


@pytest.mark.django_db
def test_existing_discovery_throttle_uses_the_same_trusted_source(settings, monkeypatch):
    from django.core.cache import cache
    from rest_framework.throttling import ScopedRateThrottle

    cache.clear()
    settings.NOCTA_TRUSTED_PROXIES = trusted_proxy_networks(["10.0.0.2"])
    monkeypatch.setattr(ScopedRateThrottle, "THROTTLE_RATES", {"discovery": "1/hour"})
    client = APIClient()
    try:
        assert (
            client.get(
                BASE + "search/",
                {"q": "fixture"},
                REMOTE_ADDR="192.0.2.3",
                HTTP_X_FORWARDED_FOR="198.51.100.8",
            ).status_code
            == 200
        )
        assert (
            client.get(
                BASE + "search/",
                {"q": "fixture"},
                REMOTE_ADDR="192.0.2.3",
                HTTP_X_FORWARDED_FOR="198.51.100.9",
            ).status_code
            == 429
        )
        assert (
            client.get(
                BASE + "search/",
                {"q": "fixture"},
                REMOTE_ADDR="10.0.0.2",
                HTTP_X_FORWARDED_FOR="198.51.100.8",
            ).status_code
            == 200
        )
    finally:
        cache.clear()


@pytest.mark.django_db
def test_rejected_source_does_not_spend_recipients_recovery_budget(monkeypatch):
    monkeypatch.setattr(
        throttles.AccountOperationThrottle,
        "THROTTLE_RATES",
        {
            **throttles.AccountOperationThrottle.THROTTLE_RATES,
            "auth": "1/hour",
            "account_reset": "1/hour",
        },
    )
    client = APIClient()
    source = "192.0.2.1"
    auth_key = throttles.derived_key("auth", f"ip:{source}")
    # Guarantee the recipient bucket executes before the exhausted source budget.
    email = next(
        candidate
        for index in range(1024)
        if throttles.derived_key(
            "account_reset.identity", candidate := f"fixture{index}@example.test"
        )
        < auth_key
    )
    url = BASE + "auth/password-reset/"
    assert (
        client.post(
            BASE + "auth/login/",
            {"username": "absent", "password": "synthetic"},
            format="json",
            REMOTE_ADDR=source,
        ).status_code
        == 401
    )
    assert client.post(url, {"email": email}, format="json", REMOTE_ADDR=source).status_code == 429
    assert not ApiRateBucket.objects.filter(
        key=throttles.derived_key("account_reset.identity", email)
    ).exists()
    assert (
        client.post(url, {"email": email}, format="json", REMOTE_ADDR="192.0.2.2").status_code
        == 202
    )


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize("operation", ["staff/mfa", "review-access"])
def test_credential_checks_share_exact_postgresql_admission(operation, monkeypatch):
    from django.core.cache import cache

    from apps.accounts.sessions import issue_session
    from apps.moderation.models import AuditEvent

    cache.clear()
    monkeypatch.setitem(throttles.AccountThrottle.THROTTLE_RATES, "staff_mfa", "2/minute")
    user = get_user_model().objects.create_user(
        username="credential-fixture", email="staff@example.test", is_staff=True
    )
    access = str(issue_session(user).access_token)
    barrier = Barrier(6, timeout=15)

    def send(index):
        close_old_connections()
        try:
            connection.ensure_connection()
            pid = connection.connection.info.backend_pid
            client = APIClient()
            if operation == "staff/mfa":
                client.credentials(HTTP_AUTHORIZATION="Bearer " + access)
            barrier.wait()
            response = client.post(
                BASE + operation + "/",
                {"username": user.username, "password": "synthetic-incorrect"},
                format="json",
                REMOTE_ADDR="192.0.2.1",
                HTTP_X_FORWARDED_FOR=f"198.51.100.{index + 1}",
            )
            return pid, response.status_code
        finally:
            close_old_connections()

    try:
        with ThreadPoolExecutor(max_workers=6) as pool:
            outcomes = list(pool.map(send, range(6)))
        assert len({pid for pid, _ in outcomes}) == 6
        scope = "staff_mfa" if operation == "staff/mfa" else "account_review_access"
        identity = str(user.pk) if operation == "staff/mfa" else "192.0.2.1"
        assert ApiRateBucket.objects.get(key=throttles.derived_key(scope, identity)).hits == 2
        assert Counter(status for _, status in outcomes) == {403: 2, 429: 4}
        assert AuditEvent.objects.filter(event="mfa.authentication_failed", actor=user).count() == (
            2 if operation == "staff/mfa" else 0
        )
    finally:
        cache.clear()


@pytest.mark.django_db
@pytest.mark.parametrize("operation", ["staff/mfa", "review-access"])
def test_credential_limiter_storage_failure_stops_sensitive_work(operation, monkeypatch, caplog):
    from django.core.cache import cache

    from apps.accounts.models import AuthSession
    from apps.accounts.sessions import issue_session
    from apps.moderation.models import AuditEvent

    cache.clear()
    user = get_user_model().objects.create_user(
        username="credential-fixture",
        email="staff@example.test",
        password="synthetic-correct",
        is_staff=True,
    )
    client = APIClient()
    if operation == "staff/mfa":
        client.credentials(HTTP_AUTHORIZATION="Bearer " + str(issue_session(user).access_token))
    sessions_before = AuthSession.objects.count()
    audit_before = AuditEvent.objects.count()
    monkeypatch.setattr(
        throttles,
        "_ADMIT",
        throttles._ADMIT.replace("accounts_apiratebucket", "fixture_missing_rate_bucket"),
    )
    try:
        response = client.post(
            BASE + operation + "/",
            {"username": user.username, "password": "synthetic-correct"},
            format="json",
        )
        assert response.status_code == 503
        assert response.json()["error"]["code"] == "account_service_unavailable"
        assert AuthSession.objects.count() == sessions_before
        assert AuditEvent.objects.count() == audit_before
        assert "fixture_missing_rate_bucket" not in str(response.data)
        assert user.username not in caplog.text and "synthetic-correct" not in caplog.text
    finally:
        cache.clear()


@pytest.mark.django_db
def test_session_and_confirmation_budgets_are_isolated(monkeypatch):
    from apps.accounts.models import AuthSession
    from apps.accounts.sessions import issue_session

    monkeypatch.setitem(throttles.AccountThrottle.THROTTLE_RATES, "account_security", "1/hour")
    source = {"REMOTE_ADDR": "192.0.2.1"}
    anonymous = APIClient()
    reset = BASE + "auth/password-reset/confirm/"
    verify = BASE + "auth/verification/confirm/"
    invalid = {"token": "X" * 32, "password": "synthetic-unused"}
    assert anonymous.post(reset, invalid, format="json", **source).status_code == 400
    assert anonymous.post(reset, invalid, format="json", **source).status_code == 429
    assert anonymous.post(verify, invalid, format="json", **source).status_code == 400
    assert not AccountChallenge.objects.exists()

    for index in range(2):
        user = get_user_model().objects.create_user(
            username=f"session-fixture-{index}", email=f"session{index}@example.test"
        )
        tokens = [issue_session(user) for _ in range(2)]
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION="Bearer " + str(tokens[0].access_token))
        assert client.get(BASE + "me/sessions/", **source).status_code == 200
        other = AuthSession.objects.get(pk=tokens[1]["sid"])
        assert (
            client.delete(BASE + f"me/sessions/{other.pk}/", REMOTE_ADDR="192.0.2.2").status_code
            == 429
        )
        other.refresh_from_db()
        assert other.revoked_at is None


@pytest.mark.django_db
def test_review_admission_rolls_back_first_budget_on_database_error():
    from apps.accounts.models import AuthSession

    # Review access has two budgets. A real PostgreSQL error on the second
    # statement checks whether the first write is rolled back with it.
    writes = 0

    def fail_second(execute, sql, params, many, context):
        nonlocal writes
        if sql == throttles._ADMIT:
            writes += 1
            if writes == 2:
                sql = sql.replace("accounts_apiratebucket", "fixture_missing_rate_bucket")
        return execute(sql, params, many, context)

    user = get_user_model().objects.create_user(
        username="review-fixture", email="review@example.test", password="synthetic-correct"
    )
    with connection.execute_wrapper(fail_second):
        response = APIClient().post(
            BASE + "review-access/",
            {"username": user.username, "password": "synthetic-correct"},
            format="json",
        )
    assert writes == 2 and response.status_code == 503
    assert not ApiRateBucket.objects.exists()
    assert not AuthSession.objects.exists()


@pytest.mark.django_db
def test_rate_bucket_cleanup_failure_preserves_budgets():
    from django.db import DatabaseError

    expired = ApiRateBucket.objects.create(
        key="b" * 64, hits=1, expires_at=timezone.now() - timedelta(seconds=1)
    )
    active = ApiRateBucket.objects.create(
        key="c" * 64, hits=3, expires_at=timezone.now() + timedelta(hours=1)
    )

    def fail_delete(execute, sql, params, many, context):
        if sql.startswith('DELETE FROM "accounts_apiratebucket"'):
            sql = sql.replace("accounts_apiratebucket", "fixture_missing_rate_bucket")
        return execute(sql, params, many, context)

    with connection.execute_wrapper(fail_delete), pytest.raises(DatabaseError):
        call_command("prune_api_rate_buckets", limit=1)
    assert ApiRateBucket.objects.filter(pk=expired.pk, hits=1).exists()
    assert ApiRateBucket.objects.filter(pk=active.pk, hits=3).exists()
