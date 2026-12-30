from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from django.db import transaction, IntegrityError  
from django.utils import timezone

from locations.models import Site
from .models import BUFFER_MINUTES, Booking, CancellationRequest  

ACTIVE_STATUSES = [Booking.Status.CONFIRMED, Booking.Status.ARRIVED, Booking.Status.IN_PROGRESS]
SLOT_STEP_MINUTES = 15
CUSTOMER_CANCEL_HOURS = 2

LATE_ARRIVAL_MINUTES = 10
AUTO_CANCEL_MINUTES = 25

STAFF_REQUEST_MIN_MINUTES = 15

# Allowed status changes made by site staff (cancellations have their own functions).
STAFF_TRANSITIONS = {
    Booking.Status.CONFIRMED: {Booking.Status.ARRIVED, Booking.Status.IN_PROGRESS},
    Booking.Status.ARRIVED: {Booking.Status.IN_PROGRESS},
    Booking.Status.IN_PROGRESS: {Booking.Status.COMPLETED},
}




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

"""CHEK-IN"""
def _check_staff(booking, user):
    if not user.can_access_site(booking.site):
        raise BookingError("You are not assigned to this site.")


def _move(booking, user, new_status):
    allowed = STAFF_TRANSITIONS.get(booking.status, set())
    if new_status not in allowed:
        raise BookingError(
            f"A booking can't go from '{booking.get_status_display()}' to "
            f"'{Booking.Status(new_status).label}'."
        )
    booking.status = new_status
    booking.updated_by = user


def check_in(booking, user):
    """The customer has arrived and waits for a free bay."""
    _check_staff(booking, user)
    now = timezone.now()
    if now > booking.start_at + timedelta(minutes=AUTO_CANCEL_MINUTES):
        raise BookingError("Check-in window closed: more than 25 minutes after the start time.")
    _move(booking, user, Booking.Status.ARRIVED)
    booking.arrived_at = now
    booking.save()
    return booking


def start_service(booking, user):
    """The car enters a bay. Allowed from Confirmed (arrived and a bay was free) or Arrived."""
    _check_staff(booking, user)
    _move(booking, user, Booking.Status.IN_PROGRESS)
    if booking.arrived_at is None:
        booking.arrived_at = timezone.now()
    booking.save()
    return booking


def complete_service(booking, user, *, is_paid=None):
    _check_staff(booking, user)
    _move(booking, user, Booking.Status.COMPLETED)
    if is_paid is not None:
        booking.is_paid = is_paid
    booking.save()
    return booking

def request_cancellation(booking, user, *, reason, comment=""):
    _check_staff(booking, user)
    if booking.status != Booking.Status.CONFIRMED:
        raise BookingError("Only confirmed bookings can have a cancellation request.")
    if booking.start_at - timezone.now() < timedelta(minutes=STAFF_REQUEST_MIN_MINUTES):
        raise BookingError("Cancellation requests must be made at least 15 minutes before the start time.")
    if not reason.is_active:
        raise BookingError("This reason is no longer available.")
    try:
        with transaction.atomic():
            return CancellationRequest.objects.create(
                booking=booking, requested_by=user, reason=reason, comment=comment,
                created_by=user, updated_by=user,
            )
    except IntegrityError:
        raise BookingError("This booking already has a pending cancellation request.")


def _expire_if_overdue(cancellation_request):
    """A pending request expires once the booking has started. Returns True if it expired."""
    if (cancellation_request.status == CancellationRequest.Status.PENDING
            and timezone.now() >= cancellation_request.booking.start_at):
        cancellation_request.status = CancellationRequest.Status.EXPIRED
        cancellation_request.save(update_fields=["status", "updated_at"])
        return True
    return False


def _review(cancellation_request, admin, new_status):
    if cancellation_request.status != CancellationRequest.Status.PENDING:
        raise BookingError("This request has already been reviewed.")
    cancellation_request.status = new_status
    cancellation_request.reviewed_by = admin
    cancellation_request.reviewed_at = timezone.now()
    cancellation_request.updated_by = admin
    cancellation_request.save()


def approve_request(cancellation_request, admin):
    if _expire_if_overdue(cancellation_request):
        raise BookingError("This request expired: the booking has already started.")
    with transaction.atomic():
        _review(cancellation_request, admin, CancellationRequest.Status.APPROVED)
        _cancel(cancellation_request.booking, admin, Booking.CancellationReason.STAFF_REQUEST)
    return cancellation_request


def reject_request(cancellation_request, admin):
    if _expire_if_overdue(cancellation_request):
        raise BookingError("This request expired: the booking has already started.")
    _review(cancellation_request, admin, CancellationRequest.Status.REJECTED)
    return cancellation_request


def expire_overdue_requests():
    """Expire every pending request whose booking has started. Used by the scheduled job."""
    return CancellationRequest.objects.filter(
        status=CancellationRequest.Status.PENDING, booking__start_at__lte=timezone.now(),
    ).update(status=CancellationRequest.Status.EXPIRED, updated_at=timezone.now())

def auto_cancel_no_shows(now=None):
    """Cancel confirmed bookings with no check-in 25 minutes after their start. Returns how many."""
    now = now or timezone.now()
    cutoff = now - timedelta(minutes=AUTO_CANCEL_MINUTES)
    return Booking.objects.filter(
        status=Booking.Status.CONFIRMED,
        arrived_at__isnull=True,
        start_at__lte=cutoff,
    ).update(
        status=Booking.Status.CANCELLED,
        cancellation_reason=Booking.CancellationReason.NO_SHOW,
        cancelled_at=now,
        updated_at=now,
    )