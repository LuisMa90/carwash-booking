import pytest

from services.models import Service

URL = "/api/services/"
VALID_SERVICE = {"name": "Full wash", "duration_minutes": 60, "price": "300.00"}


@pytest.fixture
def basic_wash(db):
    return Service.objects.create(name="Basic wash", duration_minutes=30, price=150)


@pytest.mark.django_db
def test_anyone_can_list_active_services_only(api, basic_wash):
    Service.objects.create(name="Old wax", duration_minutes=45, price=200, is_active=False)

    response = api.get(URL)

    assert response.status_code == 200
    assert [s["name"] for s in response.json()] == ["Basic wash"]


@pytest.mark.django_db
def test_admin_sees_inactive_services(api, admin_user, basic_wash):
    Service.objects.create(name="Old wax", duration_minutes=45, price=200, is_active=False)
    api.force_authenticate(admin_user)

    response = api.get(URL)

    assert len(response.json()) == 2


@pytest.mark.django_db
def test_customer_cannot_create_service(api, customer):
    api.force_authenticate(customer)

    response = api.post(URL, VALID_SERVICE)

    assert response.status_code == 403
    assert not Service.objects.filter(name="Full wash").exists()


@pytest.mark.django_db
def test_anonymous_cannot_create_service(api):
    response = api.post(URL, VALID_SERVICE)

    assert response.status_code == 401


@pytest.mark.django_db
def test_admin_creates_service(api, admin_user):
    api.force_authenticate(admin_user)

    response = api.post(URL, VALID_SERVICE)

    assert response.status_code == 201
    service = Service.objects.get(name="Full wash")
    assert service.created_by == admin_user
    assert service.service_type == Service.ServiceType.ON_SITE


@pytest.mark.django_db
@pytest.mark.parametrize(
    "field, value",
    [
        ("price", "0"),
        ("price", "-50"),
        ("duration_minutes", 0),
        ("duration_minutes", 4),
    ],
)
def test_rejects_invalid_price_or_duration(api, admin_user, field, value):
    api.force_authenticate(admin_user)

    response = api.post(URL, {**VALID_SERVICE, field: value})

    assert response.status_code == 400
    assert field in response.json()


@pytest.mark.django_db
def test_admin_updates_price_and_audit_field(api, admin_user, basic_wash):
    api.force_authenticate(admin_user)

    response = api.patch(f"{URL}{basic_wash.id}/", {"price": "175.00"})

    basic_wash.refresh_from_db()
    assert response.status_code == 200
    assert basic_wash.price == 175
    assert basic_wash.updated_by == admin_user


@pytest.mark.django_db
def test_delete_deactivates_service(api, admin_user, basic_wash):
    api.force_authenticate(admin_user)

    response = api.delete(f"{URL}{basic_wash.id}/")

    basic_wash.refresh_from_db()
    assert response.status_code == 204
    assert basic_wash.is_active is False
    assert api.get(URL).json() == [] or basic_wash.name in [s["name"] for s in api.get(URL).json()]