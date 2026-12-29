from datetime import timedelta

import pytest
from django.utils import timezone

from bookings.models import Booking
from locations.models import Site
from services.models import Service


@pytest.fixture
def booking(customer):
    site = Site.objects.create(name="S", address="A", bays=1)
    service = Service.objects.create(name="Basic", duration_minutes=30, price=150)
    return Booking.objects.create(
        site=site, service=service, customer=customer,
        start_at=timezone.now() + timedelta(hours=5),
    )


@pytest.mark.django_db
def test_customer_only_sees_own_bookings(api, customer, booking):
    other = type(customer).objects.create_user(username="otro", password="x")
    api.force_authenticate(other)

    assert api.get("/api/bookings/").json() == []
    assert api.get(f"/api/bookings/{booking.id}/").status_code == 404


@pytest.mark.django_db
def test_customer_cancels_more_than_two_hours_before(api, customer, booking):
    api.force_authenticate(customer)

    response = api.post(f"/api/bookings/{booking.id}/cancel/")

    booking.refresh_from_db()
    assert response.status_code == 200
    assert booking.cancellation_reason == Booking.CancellationReason.CUSTOMER


@pytest.mark.django_db
def test_customer_cannot_cancel_less_than_two_hours_before(api, customer, booking):
    booking.start_at = timezone.now() + timedelta(hours=1)
    booking.save()
    api.force_authenticate(customer)

    response = api.post(f"/api/bookings/{booking.id}/cancel/")

    assert response.status_code == 400