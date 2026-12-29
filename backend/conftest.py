import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

User = get_user_model()


@pytest.fixture
def api():
    return APIClient()


@pytest.fixture
def admin_user(db):
    return User.objects.create_user(username="admin", password="x", role=User.Role.ADMIN)


@pytest.fixture
def customer(db):
    return User.objects.create_user(username="ana", password="x", role=User.Role.CUSTOMER)