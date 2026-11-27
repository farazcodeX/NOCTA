import pytest
from django.contrib.auth import get_user_model
from django.core import mail
from rest_framework.test import APIClient

from apps.accounts.email_delivery import process_one

pytestmark = pytest.mark.django_db
PASSWORD = "Secure-nocta-Password-5930"


@pytest.fixture
def client():
    return APIClient()


@pytest.fixture
def user():
    return get_user_model().objects.create_user(
        username="artist", email="a@example.com", password=PASSWORD
    )


def login(client):
    r = client.post("/api/v1/auth/login/", {"username": "artist", "password": PASSWORD})
    assert r.status_code == 200, r.data
    return r.data


def test_registration_and_weak_password(client):
    r = client.post(
        "/api/v1/auth/register/",
        {"username": "New", "email": "new@example.com", "password": PASSWORD},
    )
    assert r.status_code == 201
    assert "password" not in r.data
    assert get_user_model().objects.get(username="new").check_password(PASSWORD)
    r = client.post(
        "/api/v1/auth/register/",
        {"username": "weak", "email": "weak@example.com", "password": "123"},
    )
    assert r.status_code == 400


def test_refresh_rotation_and_logout(client, user):
    tokens = login(client)
    r = client.post("/api/v1/auth/refresh/", {"refresh": tokens["refresh"]})
    assert r.status_code == 200
    assert client.post("/api/v1/auth/refresh/", {"refresh": tokens["refresh"]}).status_code == 401
    client.credentials(HTTP_AUTHORIZATION="Bearer " + r.data["access"])
    assert client.get("/api/v1/me/").status_code == 200
    assert client.post("/api/v1/auth/logout/", {"refresh": r.data["refresh"]}).status_code == 204
    assert client.get("/api/v1/me/").status_code == 401


def test_verify_and_reset_single_use(client, user):
    assert client.post("/api/v1/auth/verification/", {"email": user.email}).status_code == 202
    assert process_one()
    token = mail.outbox[-1].body.split()[-1]
    url = "/api/v1/auth/verification/confirm/"
    assert client.post(url, {"token": token}).status_code == 204
    assert client.post(url, {"token": token}).status_code == 400
    user.refresh_from_db()
    assert user.verified
    tokens = login(client)
    client.post("/api/v1/auth/password-reset/", {"email": user.email})
    assert process_one()
    token = mail.outbox[-1].body.split()[-1]
    url = "/api/v1/auth/password-reset/confirm/"
    assert (
        client.post(url, {"token": token, "password": "Another-safe-Password-229"}).status_code
        == 204
    )
    assert client.post(url, {"token": token, "password": PASSWORD}).status_code == 400
    assert client.post("/api/v1/auth/refresh/", {"refresh": tokens["refresh"]}).status_code == 401
    client.credentials(HTTP_AUTHORIZATION="Bearer " + tokens["access"])
    assert client.get("/api/v1/me/").status_code == 401


def test_private_profile_and_mass_assignment(client, user):
    user.private = True
    user.save()
    assert client.get("/api/v1/users/artist/").status_code == 404
    client.force_authenticate(user)
    assert (
        client.patch(
            "/api/v1/me/",
            {"biography": "Artist bio", "verified": True, "quota_bytes": 999},
            format="json",
        ).status_code
        == 200
    )
    user.refresh_from_db()
    assert not user.verified
    assert user.quota_bytes != 999


def test_inactive_account_and_generic_reset(client, user):
    user.is_active = False
    user.save()
    assert (
        client.post("/api/v1/auth/login/", {"username": "artist", "password": PASSWORD}).status_code
        == 401
    )
    a = client.post("/api/v1/auth/password-reset/", {"email": user.email})
    b = client.post("/api/v1/auth/password-reset/", {"email": "absent@example.com"})
    assert a.status_code == b.status_code == 202
    assert a.data == b.data
