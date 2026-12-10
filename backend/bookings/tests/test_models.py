from datetime import timedelta

import pytest
from django.utils import timezone

from bookings.models import Booking
from locations.models import Site
from services.models import Service


@pytest.mark.django_db
def test_end_at_includes_service_duration_and_buffer():
    site = Site.objects.create(name="Test site", address="Street 1", bays=2)
    service = Service.objects.create(name="Basic wash", duration_minutes=30, price=150)
    start = timezone.now()

    booking = Booking.objects.create(site=site, service=service, start_at=start)

    assert booking.end_at == start + timedelta(minutes=30 + 15)