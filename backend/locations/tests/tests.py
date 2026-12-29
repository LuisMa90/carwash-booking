import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

from locations.models import Site

User = get_user_model()


@pytest.fixture
def api():
    return APIClient()


@pytest.fixture
def admin_user():
    return User.objects.create_user(username="admin", password="x", role=User.Role.ADMIN)


@pytest.fixture
def customer():
    return User.objects.create_user(username="ana", password="x", role=User.Role.CUSTOMER)


@pytest.mark.django_db
def test_anyone_can_list_active_sites_only(api):
    Site.objects.create(name="Open", address="A", bays=2)
    Site.objects.create(name="Closed", address="B", bays=2, is_active=False)

    response = api.get("/api/sites/")

    assert response.status_code == 200
    assert [s["name"] for s in response.json()] == ["Open"]


@pytest.mark.django_db
def test_customer_cannot_create_site(api, customer):
    api.force_authenticate(customer)

    response = api.post("/api/sites/", {"name": "New", "address": "C", "bays": 1})

    assert response.status_code == 403


@pytest.mark.django_db
def test_admin_creates_site_with_audit_fields(api, admin_user):
    api.force_authenticate(admin_user)

    response = api.post("/api/sites/", {"name": "New", "address": "C", "bays": 1})

    assert response.status_code == 201
    assert Site.objects.get(name="New").created_by == admin_user


@pytest.mark.django_db
def test_delete_deactivates_instead_of_deleting(api, admin_user):
    site = Site.objects.create(name="Old", address="D", bays=1)
    api.force_authenticate(admin_user)

    response = api.delete(f"/api/sites/{site.id}/")

    site.refresh_from_db()
    assert response.status_code == 204
    assert site.is_active is False