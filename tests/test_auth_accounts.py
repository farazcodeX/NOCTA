"""M2 account integration/security tests; real PostgreSQL and real JWT verification."""

import hashlib
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from unittest.mock import patch

import jwt
import pytest
from django.contrib import admin
from django.contrib.auth import get_user_model
from django.core import mail
from django.core.cache import cache
from django.db import close_old_connections
from django.test import RequestFactory
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import AccessToken, RefreshToken
from rest_framework_simplejwt.token_blacklist.models import OutstandingToken

from apps.accounts.email_delivery import challenge_token, process_one
from apps.accounts.models import AccountChallenge, ApiRateBucket, AuthSession
from apps.accounts.sessions import issue_session
from apps.accounts.throttles import AccountOperationThrottle

pytestmark = pytest.mark.django_db
PASSWORD = "Foundation-account-Password-54293"
NEW_PASSWORD = "Changed-nocta-account-Password-4932"
User = get_user_model()
BASE = "/api/v1/"


@pytest.fixture(autouse=True)
def isolated_throttle_cache():
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def user():
    return User.objects.create_user(
        username="artist", email="artist@example.com", password=PASSWORD
    )


def login(user, password=PASSWORD):
    response = APIClient().post(
        BASE + "auth/login/", {"username": user.username, "password": password}
    )
    assert response.status_code == 200, response.data
    return response.data


def authenticated(tokens):
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION="Bearer " + tokens["access"])
    return client


def challenge(user, kind="verification"):
    response = APIClient().post(BASE + "auth/" + kind + "/", {"email": user.email})
    assert response.status_code == 202
    assert process_one()
    return mail.outbox[-1].body.split()[-1]


@pytest.mark.parametrize(
    "payload",
    [
        {"username": "new", "email": "invalid", "password": PASSWORD},
        {"username": "bad/name", "email": "new@example.com", "password": PASSWORD},
        {"username": "", "email": "new@example.com", "password": PASSWORD},
        {"username": "new", "email": "new@example.com", "password": "123"},
        {
            "username": "new",
            "email": "new@example.com",
            "password": PASSWORD,
            "password_confirm": "different",
        },
        {"username": "new", "email": "new@example.com"},
        {},
    ],
)
def test_registration_validation(payload):
    response = APIClient().post(BASE + "auth/register/", payload, format="json")
    assert response.status_code == 400
    assert "error" in response.data and User.objects.count() == 0


def test_registration_uses_manager_normalizes_and_protects_privileges():
    response = APIClient().post(
        BASE + "auth/register/",
        {
            "username": "NewArtist",
            "email": "NEW@EXAMPLE.COM",
            "password": PASSWORD,
            "password_confirm": PASSWORD,
            "is_staff": True,
            "is_superuser": True,
            "verified": True,
            "token_version": 999,
            "id": str(uuid.uuid4()),
        },
        format="json",
    )
    assert response.status_code == 201
    user = User.objects.get(username="newartist")
    assert user.email == "new@example.com" and user.check_password(PASSWORD)
    assert not user.is_staff and not user.is_superuser and not user.verified
    assert user.token_version == 0
    assert set(response.data) == {"id", "username", "email"}
    assert response["Cache-Control"] == "no-store"


@pytest.mark.parametrize("key,value", [("username", "ARTIST"), ("email", "ARTIST@EXAMPLE.COM")])
def test_registration_case_insensitive_duplicates(user, key, value):
    payload = {
        "username": "different",
        "email": "different@example.com",
        "password": PASSWORD,
        key: value,
    }
    assert APIClient().post(BASE + "auth/register/", payload).status_code == 400
    assert User.objects.count() == 1


def test_login_case_insensitive_username_and_unverified_policy(user):
    response = APIClient().post(BASE + "auth/login/", {"username": "ARTIST", "password": PASSWORD})
    assert response.status_code == 200
    assert not user.verified
    me = authenticated(response.data).get(BASE + "me/")
    assert me.status_code == 200 and me.data["verified"] is False
    # Existing verified-publisher policy remains enforced by catalog.
    assert (
        authenticated(response.data).post(BASE + "tracks/", {"title": "Unverified"}).status_code
        == 403
    )


@pytest.mark.parametrize("identifier,password", [("artist", "wrong"), ("unknown", PASSWORD)])
def test_login_failure_is_generic(user, identifier, password):
    response = APIClient().post(
        BASE + "auth/login/", {"username": identifier, "password": password}
    )
    assert response.status_code == 401
    assert response.data["error"]["code"] == "authentication_failed"
    assert "No active account found with the given credentials" in str(response.data)


@pytest.mark.parametrize(
    "route",
    [
        "auth/login/",
        "auth/register/",
        "auth/password-reset/",
        "auth/verification/",
        "auth/refresh/",
    ],
)
def test_non_object_and_malformed_requests_are_validation_errors(route):
    client = APIClient()
    assert client.post(BASE + route, [], format="json").status_code == 400
    assert (
        client.post(BASE + route, '{"broken":', content_type="application/json").status_code == 400
    )


def test_session_created_without_persisting_raw_jwt(user):
    pair = login(user)
    token = RefreshToken(pair["refresh"])
    session = AuthSession.objects.get(user=user)
    assert token["sid"] == str(session.pk)
    assert token["iss"] == "nocta" and token["aud"] == "nocta-api"
    assert session.refresh_digest == hashlib.sha256(token["jti"].encode()).hexdigest()
    assert int(session.expires_at.timestamp()) == token["exp"]
    access = AccessToken(pair["access"])
    assert access["exp"] - access["iat"] == 600
    assert token["exp"] - token["iat"] == 7 * 86400
    assert not OutstandingToken.objects.exclude(token="").exists()


def test_rotation_keeps_absolute_expiry_and_rejects_replay(user):
    pair = login(user)
    client = APIClient()
    old = RefreshToken(pair["refresh"])
    rotated = client.post(BASE + "auth/refresh/", {"refresh": pair["refresh"]})
    assert rotated.status_code == 200
    new = RefreshToken(rotated.data["refresh"])
    assert new["sid"] == old["sid"] and new["exp"] == old["exp"] and new["jti"] != old["jti"]
    assert client.post(BASE + "auth/refresh/", {"refresh": pair["refresh"]}).status_code == 401
    assert authenticated(rotated.data).get(BASE + "me/").status_code == 200
    assert not OutstandingToken.objects.exclude(token="").exists()


@pytest.mark.parametrize(
    "kind",
    [
        "expired",
        "bad-signature",
        "none-algorithm",
        "wrong-audience",
        "wrong-issuer",
        "wrong-token-type",
        "missing-session",
        "malformed-user",
        "malformed-session",
    ],
)
def test_access_token_verification_failures(user, kind):
    pair = login(user)
    token = AccessToken(pair["access"])
    if kind == "expired":
        token.set_exp(from_time=timezone.now() - timedelta(hours=1), lifetime=timedelta(seconds=1))
    elif kind == "wrong-audience":
        token["aud"] = "another-service"
    elif kind == "wrong-issuer":
        token["iss"] = "another-issuer"
    elif kind == "wrong-token-type":
        token["token_type"] = "refresh"
    elif kind == "missing-session":
        del token["sid"]
    elif kind == "malformed-user":
        token["user_id"] = "not-a-uuid"
    elif kind == "malformed-session":
        token["sid"] = ["bad"]
    raw = str(token)
    if kind == "bad-signature":
        raw = jwt.encode(token.payload, "wrong-key" * 8, algorithm="HS256")
    elif kind == "none-algorithm":
        raw = jwt.encode(token.payload, None, algorithm="none")
    elif kind in {"wrong-audience", "wrong-issuer"}:
        from rest_framework_simplejwt.settings import api_settings

        # SimpleJWT.encode overwrites aud from settings; sign this negative
        # fixture independently so it really carries the invalid audience.
        raw = jwt.encode(token.payload, api_settings.SIGNING_KEY, algorithm="HS256")
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION="Bearer " + raw)
    assert client.get(BASE + "me/").status_code == 401


@pytest.mark.parametrize(
    "kind", ["expired", "malformed", "missing-session", "malformed-user", "wrong-owner-session"]
)
def test_refresh_token_verification_failures(user, kind):
    pair = login(user)
    token = RefreshToken(pair["refresh"])
    if kind == "expired":
        token.set_exp(from_time=timezone.now() - timedelta(days=8), lifetime=timedelta(seconds=1))
    elif kind == "missing-session":
        del token["sid"]
    elif kind == "malformed-user":
        token["user_id"] = "bad-id"
    elif kind == "wrong-owner-session":
        other = User.objects.create_user(
            username="other", email="other@example.com", password=PASSWORD
        )
        token["sid"] = RefreshToken(login(other)["refresh"])["sid"]
    raw = "invalid" if kind == "malformed" else str(token)
    assert APIClient().post(BASE + "auth/refresh/", {"refresh": raw}).status_code == 401


def test_current_logout_preserves_other_device_and_immediately_denies_access(user):
    first, second = login(user), login(user)
    current = authenticated(first)
    assert current.post(BASE + "auth/logout-current/").status_code == 204
    assert current.get(BASE + "me/").status_code == 401
    assert (
        APIClient().post(BASE + "auth/refresh/", {"refresh": first["refresh"]}).status_code == 401
    )
    assert authenticated(second).get(BASE + "me/").status_code == 200
    assert (
        APIClient().post(BASE + "auth/refresh/", {"refresh": second["refresh"]}).status_code == 200
    )


@pytest.mark.parametrize("route", ["auth/logout-all/", "auth/logout/"])
def test_all_logout_including_legacy_behavior(user, route):
    first, second = login(user), login(user)
    client = authenticated(first)
    payload = {"refresh": first["refresh"]} if route.endswith("logout/") else {}
    assert client.post(BASE + route, payload).status_code == 204
    for pair in (first, second):
        assert authenticated(pair).get(BASE + "me/").status_code == 401
        assert (
            APIClient().post(BASE + "auth/refresh/", {"refresh": pair["refresh"]}).status_code
            == 401
        )
    assert not AuthSession.objects.filter(user=user, revoked_at__isnull=True).exists()


def test_logout_rejects_another_users_refresh(user):
    other = User.objects.create_user(username="other", email="other@example.com", password=PASSWORD)
    mine, theirs = login(user), login(other)
    assert (
        authenticated(mine).post(BASE + "auth/logout/", {"refresh": theirs["refresh"]}).status_code
        == 400
    )
    assert authenticated(theirs).get(BASE + "me/").status_code == 200
    assert authenticated(mine).get(BASE + "me/").status_code == 200


def test_session_listing_and_individual_ownership(user):
    first, second = login(user), login(user)
    client = authenticated(first)
    response = client.get(BASE + "me/sessions/")
    assert response.status_code == 200 and response.data["count"] == 2
    assert sum(s["current"] for s in response.data["results"]) == 1
    assert set(response.data["results"][0]) == {
        "id",
        "created_at",
        "last_used_at",
        "expires_at",
        "current",
    }
    other = User.objects.create_user(username="other", email="other@example.com", password=PASSWORD)
    other_id = RefreshToken(login(other)["refresh"])["sid"]
    assert client.delete(BASE + f"me/sessions/{other_id}/").status_code == 404
    second_id = RefreshToken(second["refresh"])["sid"]
    assert client.delete(BASE + f"me/sessions/{second_id}/").status_code == 204
    assert client.delete(BASE + f"me/sessions/{second_id}/").status_code == 204
    assert authenticated(second).get(BASE + "me/").status_code == 401
    assert client.get(BASE + "me/sessions/").data["count"] == 1


def test_expired_session_denies_valid_access_and_refresh(user):
    pair = login(user)
    AuthSession.objects.filter(user=user).update(
        created_at=timezone.now() - timedelta(days=8), expires_at=timezone.now() - timedelta(days=1)
    )
    assert authenticated(pair).get(BASE + "me/").status_code == 401
    assert APIClient().post(BASE + "auth/refresh/", {"refresh": pair["refresh"]}).status_code == 401


@pytest.mark.parametrize("reason", ["deactivate", "suspend", "password-change", "token-version"])
def test_account_status_revokes_both_token_types(user, reason):
    pair = login(user)
    if reason == "deactivate":
        assert (
            authenticated(pair).post(BASE + "auth/deactivate/", {"password": PASSWORD}).status_code
            == 204
        )
    elif reason == "suspend":
        User.objects.filter(pk=user.pk).update(
            is_active=False, token_version=user.token_version + 1
        )
    elif reason == "password-change":
        user.set_password(NEW_PASSWORD)
        user.save(update_fields=["password"])
    else:
        User.objects.filter(pk=user.pk).update(token_version=user.token_version + 1)
    assert authenticated(pair).get(BASE + "me/").status_code == 401
    assert APIClient().post(BASE + "auth/refresh/", {"refresh": pair["refresh"]}).status_code == 401
    if reason in {"deactivate", "suspend"}:
        assert (
            APIClient()
            .post(BASE + "auth/login/", {"username": user.username, "password": PASSWORD})
            .status_code
            == 401
        )


def test_stale_authenticated_user_cannot_issue_after_password_change(user):
    newer = User.objects.get(pk=user.pk)
    newer.set_password(NEW_PASSWORD)
    newer.save(update_fields=["password"])
    from rest_framework.exceptions import AuthenticationFailed

    with pytest.raises(AuthenticationFailed):
        issue_session(user)
    assert AuthSession.objects.count() == 0


@pytest.mark.parametrize("kind,purpose", [("verification", "verify"), ("password-reset", "reset")])
def test_public_resend_preserves_existing_link_and_success_consumes_all(user, kind, purpose):
    first = challenge(user, kind)
    rows = AccountChallenge.objects.filter(user=user, purpose=purpose)
    rows.update(created_at=timezone.now() - timedelta(minutes=2))
    second = challenge(user, "verification/resend" if kind == "verification" else kind)
    assert first != second
    assert rows.filter(consumed=False).count() == 2
    assert rows.filter(digest=hashlib.sha256(first.encode()).hexdigest()).exists()
    assert not rows.filter(digest=second).exists()
    payload = {"token": first, **({"password": NEW_PASSWORD} if purpose == "reset" else {})}
    url = BASE + "auth/" + kind + "/confirm/"
    assert APIClient().post(url, payload).status_code == 204
    assert APIClient().post(url, payload).status_code == 400
    assert APIClient().post(url, {**payload, "token": second}).status_code == 400
    assert not rows.filter(consumed=False).exists()


@pytest.mark.parametrize("kind", ["verification", "password-reset"])
def test_expired_challenge_and_wrong_purpose(user, kind):
    token = challenge(user, kind)
    wrong_kind = "password-reset" if kind == "verification" else "verification"
    payload = {"token": token, "password": NEW_PASSWORD}
    assert APIClient().post(BASE + "auth/" + wrong_kind + "/confirm/", payload).status_code == 400
    AccountChallenge.objects.filter(user=user).update(
        expires_at=timezone.now() - timedelta(seconds=1)
    )
    assert APIClient().post(BASE + "auth/" + kind + "/confirm/", payload).status_code == 400


@pytest.mark.parametrize("token", ["", "bad", "x" * 129, "!" * 64, "x" * 64])
def test_invalid_challenge_tokens(token):
    assert (
        APIClient().post(BASE + "auth/verification/confirm/", {"token": token}).status_code == 400
    )


def test_email_token_cannot_be_retargeted_to_client_user_id(user):
    other = User.objects.create_user(username="other", email="other@example.com", password=PASSWORD)
    token = challenge(user)
    assert (
        APIClient()
        .post(BASE + "auth/verification/confirm/", {"token": token, "user_id": str(other.pk)})
        .status_code
        == 204
    )
    user.refresh_from_db()
    other.refresh_from_db()
    assert user.verified and not other.verified


def test_verification_resend_for_verified_and_unknown_is_generic(user):
    user.verified = True
    user.save()
    client = APIClient()
    a = client.post(BASE + "auth/verification/resend/", {"email": user.email})
    b = client.post(BASE + "auth/verification/resend/", {"email": "unknown@example.com"})
    assert a.status_code == b.status_code == 202 and a.data == b.data
    assert len(mail.outbox) == 0


@pytest.mark.parametrize("kind", ["verification", "password-reset"])
def test_delivery_failure_does_not_enumerate_or_leave_usable_challenge(user, kind):
    with patch(
        "apps.accounts.email_delivery.get_connection",
        side_effect=PermissionError("SMTP private credential"),
    ):
        known = APIClient().post(BASE + "auth/" + kind + "/", {"email": user.email})
        assert process_one()
    unknown = APIClient().post(BASE + "auth/" + kind + "/", {"email": "unknown@example.com"})
    assert known.status_code == unknown.status_code == 202 and known.data == unknown.data
    assert not AccountChallenge.objects.filter(user=user, consumed=False).exists()
    assert b"SMTP" not in known.content


def test_reset_validates_password_and_revokes_all_devices(user):
    first, second = login(user), login(user)
    token = challenge(user, "password-reset")
    url = BASE + "auth/password-reset/confirm/"
    assert APIClient().post(url, {"token": token, "password": "123"}).status_code == 400
    assert (
        APIClient()
        .post(url, {"token": token, "password": NEW_PASSWORD, "password_confirm": "wrong"})
        .status_code
        == 400
    )
    assert (
        APIClient()
        .post(url, {"token": token, "password": NEW_PASSWORD, "password_confirm": NEW_PASSWORD})
        .status_code
        == 204
    )
    for pair in (first, second):
        assert authenticated(pair).get(BASE + "me/").status_code == 401
        assert (
            APIClient().post(BASE + "auth/refresh/", {"refresh": pair["refresh"]}).status_code
            == 401
        )
    assert authenticated(login(user, NEW_PASSWORD)).get(BASE + "me/").status_code == 200


def test_challenge_ttl_is_configurable(user, settings):
    settings.NOCTA_CHALLENGE_TTL_SECONDS = 120
    before = timezone.now()
    challenge(user)
    expiry = AccountChallenge.objects.get(user=user).expires_at
    assert before + timedelta(seconds=120) <= expiry <= timezone.now() + timedelta(seconds=120)


def test_profile_permissions_public_fields_and_immutable_email(user):
    pair = login(user)
    client = authenticated(pair)
    other = User.objects.create_user(
        username="other", email="private@example.com", password=PASSWORD
    )
    response = client.patch(
        BASE + "me/",
        {
            "first_name": "Stage",
            "biography": "Music",
            "private": True,
            "email": "hijack@example.com",
            "is_staff": True,
            "is_superuser": True,
            "verified": True,
            "token_version": 5,
            "id": str(other.pk),
        },
        format="json",
    )
    assert response.status_code == 200 and response["Cache-Control"] == "no-store"
    user.refresh_from_db()
    assert user.first_name == "Stage" and user.biography == "Music" and user.private
    assert (
        user.email == "artist@example.com"
        and not user.verified
        and not user.is_staff
        and not user.is_superuser
    )
    assert APIClient().get(BASE + "users/artist/").status_code == 404
    public = APIClient().get(BASE + "users/other/")
    assert public.status_code == 200
    assert not (
        {"email", "password", "token_version", "quota_bytes", "used_bytes", "is_staff"}
        & set(public.data)
    )
    assert client.patch(BASE + "users/other/", {"biography": "tamper"}).status_code == 405
    assert client.patch(BASE + "me/", {"biography": "x" * 2001}, format="json").status_code == 400
    assert APIClient().patch(BASE + "me/", {"biography": "tamper"}).status_code == 401


@pytest.mark.parametrize(
    "route,scope,payload",
    [
        ("auth/register/", "register", {"username": "bad", "email": "invalid"}),
        ("auth/login/", "login", {"username": "absent", "password": PASSWORD}),
        ("auth/refresh/", "refresh", {"refresh": "invalid"}),
        ("auth/password-reset/", "reset", {"email": "absent@example.com"}),
        ("auth/verification/", "verify", {"email": "absent@example.com"}),
        ("auth/verification/resend/", "verify", {"email": "absent@example.com"}),
    ],
)
def test_operation_rate_limits(route, scope, payload, monkeypatch):
    monkeypatch.setattr(
        AccountOperationThrottle,
        "THROTTLE_RATES",
        {**AccountOperationThrottle.THROTTLE_RATES, "account_" + scope: "1/hour"},
    )
    client = APIClient()
    assert client.post(BASE + route, payload).status_code != 429
    response = client.post(BASE + route, payload)
    assert response.status_code == 429 and "error" in response.data and "Retry-After" in response


def test_login_abuse_does_not_spend_target_budget_from_another_source(user, monkeypatch):
    monkeypatch.setattr(
        AccountOperationThrottle,
        "THROTTLE_RATES",
        {**AccountOperationThrottle.THROTTLE_RATES, "account_login": "1/hour"},
    )
    first, second = APIClient(REMOTE_ADDR="192.0.2.1"), APIClient(REMOTE_ADDR="192.0.2.2")
    url = BASE + "auth/login/"
    payload = {"username": user.username.upper(), "password": "synthetic-incorrect-password"}
    assert first.post(url, payload).status_code == 401
    assert first.post(url, payload).status_code == 429
    assert second.post(url, {"username": user.username, "password": PASSWORD}).status_code == 200
    ApiRateBucket.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
    assert first.post(url, {"username": user.username, "password": PASSWORD}).status_code == 200
    keys = list(ApiRateBucket.objects.values_list("key", flat=True))
    assert keys and all(len(key) == 64 for key in keys)
    assert all(user.username not in key and payload["password"] not in key for key in keys)


@pytest.mark.parametrize(
    ("route", "scope"),
    [("password-reset", "reset"), ("verification/resend", "verify")],
)
def test_public_recovery_throttle_keys_only_the_requested_email(user, route, scope, monkeypatch):
    monkeypatch.setattr(
        AccountOperationThrottle,
        "THROTTLE_RATES",
        {**AccountOperationThrottle.THROTTLE_RATES, f"account_{scope}": "1/hour"},
    )
    first, second = APIClient(REMOTE_ADDR="192.0.2.1"), APIClient(REMOTE_ADDR="192.0.2.2")
    url = BASE + f"auth/{route}/"
    initial = first.post(url, {"email": user.email.upper(), "username": "unused-a"})
    assert initial.status_code == 202
    blocked = second.post(url, {"email": user.email, "username": "unused-b"})
    assert blocked.status_code == 429 and "Retry-After" in blocked
    unknown = APIClient(REMOTE_ADDR="192.0.2.3").post(url, {"email": "unknown@example.test"})
    assert unknown.status_code == 202 and unknown.data == initial.data
    assert initial["Cache-Control"] == unknown["Cache-Control"] == "no-store"
    assert AccountChallenge.objects.filter(user=user, purpose=scope).count() == 1
    keys = list(ApiRateBucket.objects.values_list("key", flat=True))
    assert keys and all(user.email not in key and "unused-" not in key for key in keys)


def test_spoofed_forwarded_ip_does_not_bypass_default_rate(monkeypatch):
    monkeypatch.setattr(
        AccountOperationThrottle,
        "THROTTLE_RATES",
        {**AccountOperationThrottle.THROTTLE_RATES, "auth": "1/hour"},
    )
    client = APIClient()
    assert (
        client.post(
            BASE + "auth/password-reset/",
            {"email": "unknown@example.com"},
            HTTP_X_FORWARDED_FOR="192.0.2.1",
        ).status_code
        == 202
    )
    assert (
        client.post(
            BASE + "auth/password-reset/",
            {"email": "unknown@example.com"},
            HTTP_X_FORWARDED_FOR="192.0.2.2",
        ).status_code
        == 429
    )


def test_admin_hides_raw_tokens_and_revokes_on_status_change(user):
    pair = login(user)
    token = OutstandingToken.objects.get(user=user)
    token.token = "legacy-private-token"
    token.save(update_fields=["token"])
    superuser = User.objects.create_superuser(
        username="admin", email="admin@example.com", password=PASSWORD
    )
    client = APIClient()
    client.force_login(superuser)
    # Preserve the admin regression under the now-required OTP-verified session.
    from django_otp.plugins.otp_totp.models import TOTPDevice
    from django_otp.oath import totp

    device = TOTPDevice.objects.create(user=superuser, confirmed=True)
    assert device.verify_token(str(totp(device.bin_key)))
    session = client.session
    session["otp_device_id"] = device.persistent_id
    session.save()
    response = client.get(f"/admin/token_blacklist/outstandingtoken/{token.pk}/change/")
    assert response.status_code == 200
    assert b"legacy-private-token" not in response.content
    model_admin = admin.site._registry[User]
    user.is_active = False
    request = RequestFactory().post("/admin/")
    request.user = superuser
    model_admin.save_model(request, user, None, True)
    assert AuthSession.objects.get(user=user).revoked_at is not None
    assert authenticated(pair).get(BASE + "me/").status_code == 401


@pytest.mark.django_db(transaction=True)
def test_concurrent_current_session_refresh_has_one_winner(user):
    pair = login(user)

    def rotate(_):
        close_old_connections()
        try:
            return (
                APIClient().post(BASE + "auth/refresh/", {"refresh": pair["refresh"]}).status_code
            )
        finally:
            close_old_connections()

    with ThreadPoolExecutor(max_workers=2) as executor:
        assert sorted(executor.map(rotate, range(2))) == [200, 401]


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize("kind", ["verification", "password-reset"])
def test_concurrent_challenge_consumption_is_one_time(user, kind):
    token = challenge(user, kind)

    def confirm(_):
        close_old_connections()
        try:
            return (
                APIClient()
                .post(
                    BASE + "auth/" + kind + "/confirm/", {"token": token, "password": NEW_PASSWORD}
                )
                .status_code
            )
        finally:
            close_old_connections()

    with ThreadPoolExecutor(max_workers=2) as executor:
        assert sorted(executor.map(confirm, range(2))) == [204, 400]


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize("kind,purpose", [("verification", "verify"), ("password-reset", "reset")])
def test_concurrent_public_requests_coalesce_to_single_delivery(user, kind, purpose):
    def request_email(_):
        close_old_connections()
        try:
            return APIClient().post(BASE + "auth/" + kind + "/", {"email": user.email}).status_code
        finally:
            close_old_connections()

    with ThreadPoolExecutor(max_workers=2) as executor:
        assert list(executor.map(request_email, range(2))) == [202, 202]
    rows = AccountChallenge.objects.filter(user=user, purpose=purpose)
    assert rows.count() == rows.filter(consumed=False).count() == 1
    assert process_one()
    assert not process_one()
    assert len(mail.outbox) == 1
    token = challenge_token(rows.get())
    assert mail.outbox[0].body.split()[-1] == token
    url = BASE + "auth/" + kind + "/confirm/"
    payload = {"token": token, "password": NEW_PASSWORD}
    assert APIClient().post(url, payload).status_code == 204
    assert APIClient().post(url, payload).status_code == 400


def test_admin_email_change_requires_reverification_and_consumes_challenges(user):
    pair = login(user)
    token = challenge(user)
    user.verified = True
    user.save(update_fields=["verified"])
    user.email = "new@example.com"
    request = RequestFactory().post("/admin/")
    request.user = User.objects.create_superuser(
        username="admin", email="admin@example.com", password=PASSWORD
    )
    admin.site._registry[User].save_model(request, user, None, True)
    user.refresh_from_db()
    assert not user.verified and AuthSession.objects.get(user=user).revoked_at
    assert authenticated(pair).get(BASE + "me/").status_code == 401
    assert (
        APIClient().post(BASE + "auth/verification/confirm/", {"token": token}).status_code == 400
    )


@pytest.mark.parametrize(
    "changes,expected",
    [
        ({"NOCTA_JWT_SIGNING_KEY": "weak"}, "NOCTA_JWT_SIGNING_KEY"),
        ({"NOCTA_JWT_ACCESS_MINUTES": "0"}, "NOCTA_JWT_ACCESS_MINUTES"),
        ({"NOCTA_JWT_ACCESS_MINUTES": "16"}, "NOCTA_JWT_ACCESS_MINUTES"),
        ({"NOCTA_JWT_SESSION_DAYS": "31"}, "NOCTA_JWT_SESSION_DAYS"),
        ({"NOCTA_CHALLENGE_TTL_SECONDS": "30"}, "NOCTA_CHALLENGE_TTL_SECONDS"),
        ({"NOCTA_RATE_ACCOUNT_LOGIN": "unlimited"}, "throttle rate"),
        ({"EMAIL_TIMEOUT": "0"}, "EMAIL_TIMEOUT"),
        ({"NOCTA_NUM_PROXIES": "-1"}, "NOCTA_NUM_PROXIES"),
    ],
)
def test_authentication_configuration_is_validated(changes, expected):
    from tests.test_configuration import settings_process

    result = settings_process("nocta.settings.production", changes)
    assert result.returncode != 0 and expected in result.stderr


def test_independent_signing_key_and_configurable_lifetimes():
    from tests.test_configuration import settings_process

    result = settings_process(
        "nocta.settings.production",
        {
            "NOCTA_JWT_SIGNING_KEY": "synthetic-separate-test-only-key-987654" * 2,
            "NOCTA_JWT_ACCESS_MINUTES": "15",
            "NOCTA_JWT_SESSION_DAYS": "3",
        },
        """
import django
django.setup()
from django.conf import settings
from rest_framework_simplejwt.settings import api_settings
assert api_settings.SIGNING_KEY != settings.SECRET_KEY
assert api_settings.ALGORITHM == 'HS256'
assert api_settings.ACCESS_TOKEN_LIFETIME.total_seconds() == 900
assert api_settings.REFRESH_TOKEN_LIFETIME.total_seconds() == 259200
""",
    )
    assert result.returncode == 0, result.stderr


def test_refresh_endpoint_rejects_access_tokens(user):
    pair = login(user)
    assert APIClient().post(BASE + "auth/refresh/", {"refresh": pair["access"]}).status_code == 401


@pytest.mark.parametrize("kind", ["verification", "password-reset"])
def test_tampered_challenge_is_rejected_without_state_change(user, kind):
    token = challenge(user, kind)
    altered = ("a" if token[0] != "a" else "b") + token[1:]
    result = APIClient().post(
        BASE + f"auth/{kind}/confirm/", {"token": altered, "password": NEW_PASSWORD}
    )
    assert result.status_code == 400 and altered.encode() not in result.content
    user.refresh_from_db()
    assert user.check_password(PASSWORD) and not user.verified
    assert AccountChallenge.objects.filter(user=user, consumed=False).count() == 1


def test_password_reset_token_owner_is_derived_from_digest(user):
    other = User.objects.create_user(
        username="other", email="other@example.test", password=PASSWORD
    )
    token = challenge(user, "password-reset")
    url = BASE + "auth/password-reset/confirm/"
    assert (
        APIClient()
        .post(url, {"token": token, "password": NEW_PASSWORD, "user_id": str(other.pk)})
        .status_code
        == 204
    )
    user.refresh_from_db()
    other.refresh_from_db()
    assert user.check_password(NEW_PASSWORD) and other.check_password(PASSWORD)


def test_stale_profile_update_does_not_restore_account_security_state(user):
    from django.contrib.auth.hashers import make_password

    new_password = make_password(NEW_PASSWORD)
    User.objects.filter(pk=user.pk).update(
        password=new_password,
        token_version=8,
        email="changed@example.test",
        verified=True,
        is_active=False,
        quota_bytes=2048,
    )
    # Supply the earlier authenticated snapshot, as an in-flight request would hold.
    client = APIClient()
    client.force_authenticate(user)
    assert (
        client.patch(BASE + "me/", {"biography": "Allowed update"}, format="json").status_code
        == 200
    )
    user.refresh_from_db()
    assert user.biography == "Allowed update"
    assert user.password == new_password and user.token_version == 8
    assert user.email == "changed@example.test" and user.verified
    assert not user.is_active and user.quota_bytes == 2048


def test_profile_write_budget_is_account_scoped_and_excludes_reads(user, monkeypatch):
    from apps.accounts.throttles import AccountProfileThrottle

    monkeypatch.setattr(AccountProfileThrottle, "THROTTLE_RATES", {"account_profile": "1/hour"})
    other = User.objects.create_user(
        username="other", email="other@example.test", password=PASSWORD
    )
    first, second = APIClient(), APIClient()
    first.force_authenticate(user)
    second.force_authenticate(other)
    url = BASE + "me/"
    assert first.patch(url, {"biography": "First"}, format="json").status_code == 200
    response = first.patch(url, {"biography": "Blocked"}, format="json")
    assert response.status_code == 429 and "Retry-After" in response
    assert first.get(url).status_code == 200
    assert second.patch(url, {"biography": "Unrelated"}, format="json").status_code == 200
    user.refresh_from_db()
    assert user.biography == "First"
    keys = list(ApiRateBucket.objects.values_list("key", flat=True))
    assert keys and all(str(user.pk) not in key for key in keys)


def test_security_events_omit_authentication_and_recovery_material(user, caplog):
    import json
    from nocta.observability import SafeJSONFormatter

    with caplog.at_level("INFO", logger="nocta.account.security"):
        assert (
            APIClient()
            .post(
                BASE + "auth/login/", {"username": user.username, "password": "incorrect-synthetic"}
            )
            .status_code
            == 401
        )
        pair = login(user)
        token = challenge(user, "password-reset")
        response = APIClient().post(
            BASE + "auth/password-reset/confirm/", {"token": token, "password": NEW_PASSWORD}
        )
        assert response.status_code == 204 and not response.content
    logs = [
        SafeJSONFormatter().format(record)
        for record in caplog.records
        if record.name == "nocta.account.security"
    ]
    assert [json.loads(line)["event"] for line in logs] == [
        "login_rejected",
        "login_succeeded",
        "password_reset_completed",
    ]
    for secret in (
        user.email,
        user.username,
        PASSWORD,
        NEW_PASSWORD,
        "incorrect-synthetic",
        token,
        *pair.values(),
    ):
        assert secret not in "\n".join(logs)


def test_admin_cookie_login_requires_csrf():
    response = APIClient(enforce_csrf_checks=True).post(
        "/admin/login/", {"username": "synthetic-admin", "password": PASSWORD}
    )
    assert response.status_code == 403
