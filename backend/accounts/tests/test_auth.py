import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

User = get_user_model()


@pytest.fixture
def client():
    return APIClient()


@pytest.mark.django_db
def test_register_creates_customer_even_if_role_is_sent(client):
    response = client.post("/api/auth/register/", {
        "username": "ana", "email": "ana@test.com",
        "password": "Str0ngPass!2026", "role": "admin",
    })

    assert response.status_code == 201
    assert User.objects.get(username="ana").role == User.Role.CUSTOMER


@pytest.mark.django_db
def test_register_rejects_weak_password(client):
    response = client.post("/api/auth/register/", {"username": "bob", "password": "123"})

    assert response.status_code == 400


@pytest.mark.django_db
def test_login_returns_tokens_and_me_requires_them(client):
    User.objects.create_user(username="ana", password="Str0ngPass!2026")

    assert client.get("/api/auth/me/").status_code == 401

    tokens = client.post("/api/auth/login/", {"username": "ana", "password": "Str0ngPass!2026"}).json()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")

    assert client.get("/api/auth/me/").status_code == 200