from datetime import timedelta

import pytest
from django.utils import timezone

from bookings.models import Booking
from bookings.services import BookingError, check_in, complete_service, start_service
from locations.models import Site
from services.models import Service


@pytest.fixture
def site(db):
    return Site.objects.create(name="Downtown", address="A", bays=1)


@pytest.fixture
def booking(site, customer):
    service = Service.objects.create(name="Basic", duration_minutes=30, price=150)
    return Booking.objects.create(
        site=site, service=service, customer=customer, start_at=timezone.now() + timedelta(minutes=5),
    )


def test_full_happy_path(booking, staff_factory):
    staff = staff_factory(booking.site)

    check_in(booking, staff)
    start_service(booking, staff)
    complete_service(booking, staff, is_paid=True)

    booking.refresh_from_db()
    assert booking.status == Booking.Status.COMPLETED
    assert booking.is_paid is True
    assert booking.arrived_at is not None


def test_can_start_directly_from_confirmed(booking, staff_factory):
    start_service(booking, staff_factory(booking.site))

    assert booking.status == Booking.Status.IN_PROGRESS
    assert booking.arrived_at is not None


def test_cannot_complete_before_starting(booking, staff_factory):
    with pytest.raises(BookingError, match="can't go from"):
        complete_service(booking, staff_factory(booking.site))


def test_completed_booking_cannot_go_back(booking, staff_factory):
    staff = staff_factory(booking.site)
    start_service(booking, staff)
    complete_service(booking, staff)

    with pytest.raises(BookingError):
        start_service(booking, staff)


def test_staff_from_another_site_is_rejected(booking, staff_factory):
    other_site = Site.objects.create(name="Other", address="B", bays=1)

    with pytest.raises(BookingError, match="not assigned"):
        check_in(booking, staff_factory(other_site))


def test_late_arrival_is_flagged(booking, staff_factory):
    booking.start_at = timezone.now() - timedelta(minutes=12)
    booking.save()

    check_in(booking, staff_factory(booking.site))

    assert booking.is_late_arrival is True


def test_check_in_closed_after_25_minutes(booking, staff_factory):
    booking.start_at = timezone.now() - timedelta(minutes=26)
    booking.save()

    with pytest.raises(BookingError, match="window closed"):
        check_in(booking, staff_factory(booking.site))


@pytest.mark.django_db
def test_customer_cannot_use_staff_actions(api, customer, booking):
    api.force_authenticate(customer)

    response = api.post(f"/api/bookings/{booking.id}/check-in/")

    assert response.status_code == 403