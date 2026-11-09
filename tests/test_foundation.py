import pytest
from django.contrib.auth import get_user_model
from django.db import IntegrityError, connection, transaction
from rest_framework.test import APIClient


@pytest.mark.django_db
def test_health_uses_postgres():
    assert connection.vendor == "postgresql"
    response = APIClient().get("/api/v1/health/")
    assert response.status_code == 200
    assert response.json() == {"service": "NOCTA", "status": "ok"}


@pytest.mark.django_db
def test_user_identity_case_insensitive():
    User = get_user_model()
    User.objects.create_user(username="Artist", email="artist@example.com", password="sample")
    with pytest.raises(IntegrityError), transaction.atomic():
        User.objects.create_user(username="artist", email="other@example.com")
    with pytest.raises(IntegrityError), transaction.atomic():
        User.objects.create_user(username="other", email="ARTIST@example.com")
