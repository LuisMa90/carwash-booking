from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

import pytest
from django.utils import timezone

from bookings.services import BookingError, available_slots, create_booking, peak_usage
from locations.models import OpeningHours, Site
from services.models import Service


@pytest.fixture
def site(db):
    site = Site.objects.create(name="Downtown", address="A", bays=1, timezone="America/Chihuahua")
    for weekday in range(7):
        OpeningHours.objects.create(site=site, weekday=weekday, opens_at=time(9), closes_at=time(19))
    return site


@pytest.fixture
def wash(db):
    return Service.objects.create(name="Basic", duration_minutes=30, price=150)  # 30 + 15 buffer = 45 min


def at(site, hour, minute=0, days_ahead=7):
    day = timezone.now().astimezone(ZoneInfo(site.timezone)).date() + timedelta(days=days_ahead)
    return datetime.combine(day, time(hour, minute), tzinfo=ZoneInfo(site.timezone))


def book(site, wash, start, user):
    return create_booking(site=site, service=wash, start_at=start, created_by=user)


def test_rejects_when_all_bays_are_taken(site, wash, customer):
    book(site, wash, at(site, 10), customer)

    with pytest.raises(BookingError, match="No bays"):
        book(site, wash, at(site, 10, 30), customer)


def test_allows_booking_that_starts_when_another_ends(site, wash, customer):
    book(site, wash, at(site, 10), customer)  # 10:00–10:45

    booking = book(site, wash, at(site, 10, 45), customer)

    assert booking.pk is not None


def test_two_bays_allow_two_simultaneous_bookings(site, wash, customer):
    site.bays = 2
    site.save()
    book(site, wash, at(site, 10), customer)

    assert book(site, wash, at(site, 10), customer).pk is not None


def test_rejects_booking_outside_opening_hours(site, wash, customer):
    with pytest.raises(BookingError, match="opening hours"):
        book(site, wash, at(site, 18, 30), customer)  # would end 19:15


def test_cancelled_bookings_free_the_bay(site, wash, customer):
    first = book(site, wash, at(site, 10), customer)
    first.status = first.Status.CANCELLED
    first.save()

    assert book(site, wash, at(site, 10), customer).pk is not None


def test_peak_usage_counts_simultaneous_cars_not_overlaps():
    base = timezone.now()
    first = (base, base + timedelta(minutes=45))
    second = (base + timedelta(minutes=60), base + timedelta(minutes=105))
    new_start, new_end = base + timedelta(minutes=30), base + timedelta(minutes=75)

    assert peak_usage([first, second], new_start, new_end) == 1


def test_available_slots_skip_taken_times(site, wash, customer):
    book(site, wash, at(site, 10), customer)

    slots = available_slots(site, wash, at(site, 10).date())

    assert at(site, 9) in slots
    assert at(site, 10) not in slots
    assert at(site, 10, 45) in slots