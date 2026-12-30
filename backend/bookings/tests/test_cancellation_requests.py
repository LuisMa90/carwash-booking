from datetime import timedelta

import pytest
from django.utils import timezone

from bookings import services as booking_services
from bookings.models import Booking, CancellationRequest, CancellationRequestReason
from bookings.services import BookingError
from locations.models import Site
from services.models import Service


@pytest.fixture
def booking(customer):
    site = Site.objects.create(name="Downtown", address="A", bays=1)
    service = Service.objects.create(name="Basic", duration_minutes=30, price=150)
    return Booking.objects.create(
        site=site, service=service, customer=customer, start_at=timezone.now() + timedelta(hours=1),
    )


@pytest.fixture
def reason(db):
    return CancellationRequestReason.objects.create(name="Walk-in served by mistake")


@pytest.fixture
def staff(booking, staff_factory):
    return staff_factory(booking.site)


def test_approve_cancels_booking_with_staff_reason(booking, reason, staff, admin_user):
    request = booking_services.request_cancellation(booking, staff, reason=reason)

    booking_services.approve_request(request, admin_user)

    booking.refresh_from_db()
    assert request.status == CancellationRequest.Status.APPROVED
    assert booking.status == Booking.Status.CANCELLED
    assert booking.cancellation_reason == Booking.CancellationReason.STAFF_REQUEST


def test_reject_keeps_booking_confirmed(booking, reason, staff, admin_user):
    request = booking_services.request_cancellation(booking, staff, reason=reason)

    booking_services.reject_request(request, admin_user)

    booking.refresh_from_db()
    assert booking.status == Booking.Status.CONFIRMED


def test_only_one_pending_request_per_booking(booking, reason, staff):
    booking_services.request_cancellation(booking, staff, reason=reason)

    with pytest.raises(BookingError, match="already has a pending"):
        booking_services.request_cancellation(booking, staff, reason=reason)


def test_new_request_allowed_after_rejection(booking, reason, staff, admin_user):
    first = booking_services.request_cancellation(booking, staff, reason=reason)
    booking_services.reject_request(first, admin_user)

    second = booking_services.request_cancellation(booking, staff, reason=reason)

    assert second.pk != first.pk


def test_request_needs_15_minutes_notice(booking, reason, staff):
    booking.start_at = timezone.now() + timedelta(minutes=10)
    booking.save()

    with pytest.raises(BookingError, match="15 minutes"):
        booking_services.request_cancellation(booking, staff, reason=reason)


def test_pending_request_expires_when_booking_starts(booking, reason, staff, admin_user):
    request = booking_services.request_cancellation(booking, staff, reason=reason)
    Booking.objects.filter(pk=booking.pk).update(start_at=timezone.now() - timedelta(minutes=1))
    request.booking.refresh_from_db()

    with pytest.raises(BookingError, match="expired"):
        booking_services.approve_request(request, admin_user)

    request.refresh_from_db()
    assert request.status == CancellationRequest.Status.EXPIRED


def test_expire_overdue_requests_in_bulk(booking, reason, staff):
    booking_services.request_cancellation(booking, staff, reason=reason)
    Booking.objects.filter(pk=booking.pk).update(start_at=timezone.now() - timedelta(minutes=1))

    assert booking_services.expire_overdue_requests() == 1


@pytest.mark.django_db
def test_customer_cannot_request_cancellation(api, customer, booking, reason):
    api.force_authenticate(customer)

    response = api.post(f"/api/bookings/{booking.id}/cancellation-request/", {"reason": reason.id})

    assert response.status_code == 403


@pytest.mark.django_db
def test_staff_cannot_approve(api, booking, reason, staff):
    request = booking_services.request_cancellation(booking, staff, reason=reason)
    api.force_authenticate(staff)

    response = api.post(f"/api/cancellation-requests/{request.id}/approve/")

    assert response.status_code == 403