from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from django.db import transaction
from django.utils import timezone

from locations.models import Site
from .models import BUFFER_MINUTES, Booking

ACTIVE_STATUSES = [Booking.Status.CONFIRMED, Booking.Status.ARRIVED, Booking.Status.IN_PROGRESS]
SLOT_STEP_MINUTES = 15
CUSTOMER_CANCEL_HOURS = 2


class BookingError(Exception):
    """A business rule was broken; the message is safe to show to the user."""


def booking_end(start, service):
    return start + timedelta(minutes=service.duration_minutes + BUFFER_MINUTES)


def opening_window(site, local_date):
    """Opening and closing datetimes for that day in the site's time zone, or None if closed."""
    hours = site.opening_hours.filter(weekday=local_date.weekday()).first()
    if not hours or hours.is_closed or not hours.opens_at or not hours.closes_at:
        return None
    tz = ZoneInfo(site.timezone)
    return (
        datetime.combine(local_date, hours.opens_at, tzinfo=tz),
        datetime.combine(local_date, hours.closes_at, tzinfo=tz),
    )


def peak_usage(intervals, start, end):
    """Max number of bookings running at the same moment between start and end."""
    events = []
    for s, e in intervals:
        s, e = max(s, start), min(e, end)
        if s < e:
            events += [(s, 1), (e, -1)]
    events.sort()  # at the same time, -1 (a car leaves) is handled before +1 (a car arrives)
    peak = current = 0
    for _, delta in events:
        current += delta
        peak = max(peak, current)
    return peak


def _active_intervals(site, start, end):
    return list(
        Booking.objects.filter(
            site=site, status__in=ACTIVE_STATUSES, start_at__lt=end, end_at__gt=start
        ).values_list("start_at", "end_at")
    )


def available_slots(site, service, local_date):
    window = opening_window(site, local_date)
    if window is None:
        return []
    opens, closes = window
    day_intervals = _active_intervals(site, opens, closes)  # one query for the whole day
    now = timezone.now()

    slots = []
    start = opens
    while booking_end(start, service) <= closes:
        end = booking_end(start, service)
        if start > now and peak_usage(day_intervals, start, end) < site.bays:
            slots.append(start)
        start += timedelta(minutes=SLOT_STEP_MINUTES)
    return slots


def create_booking(*, site, service, start_at, created_by, customer=None,
                   source=Booking.Source.ONLINE, payment_method=Booking.PaymentMethod.CASH,
                   walk_in_name="", walk_in_phone=""):
    if not site.is_active or not service.is_active:
        raise BookingError("This site or service is not available.")
    if start_at <= timezone.now():
        raise BookingError("Bookings must start in the future.")

    end_at = booking_end(start_at, service)
    local_date = start_at.astimezone(ZoneInfo(site.timezone)).date()
    window = opening_window(site, local_date)
    if window is None or start_at < window[0] or end_at > window[1]:
        raise BookingError("The booking is outside the site's opening hours.")

    with transaction.atomic():
        # Lock the site row: two requests for the same site wait for each other,
        # so they can't both take the last free bay.
        Site.objects.select_for_update().get(pk=site.pk)
        if peak_usage(_active_intervals(site, start_at, end_at), start_at, end_at) >= site.bays:
            raise BookingError("No bays available at that time.")
        return Booking.objects.create(
            site=site, service=service, start_at=start_at, customer=customer,
            source=source, payment_method=payment_method,
            walk_in_name=walk_in_name, walk_in_phone=walk_in_phone,
            created_by=created_by, updated_by=created_by,
        )


def cancel_by_customer(booking, user):
    if booking.customer_id != user.id:
        raise BookingError("You can only cancel your own bookings.")
    if booking.status != Booking.Status.CONFIRMED:
        raise BookingError("Only confirmed bookings can be cancelled.")
    if booking.start_at - timezone.now() < timedelta(hours=CUSTOMER_CANCEL_HOURS):
        raise BookingError("Bookings can only be cancelled up to 2 hours before the start time.")
    _cancel(booking, user, Booking.CancellationReason.CUSTOMER)


def cancel_by_admin(booking, user):
    if booking.status in [Booking.Status.COMPLETED, Booking.Status.CANCELLED]:
        raise BookingError("This booking can no longer be cancelled.")
    _cancel(booking, user, Booking.CancellationReason.ADMIN)


def _cancel(booking, user, reason):
    booking.status = Booking.Status.CANCELLED
    booking.cancellation_reason = reason
    booking.cancelled_by = user
    booking.cancelled_at = timezone.now()
    booking.updated_by = user
    booking.save()