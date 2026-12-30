from django.core.management.base import BaseCommand

from bookings.services import auto_cancel_no_shows, expire_overdue_requests


class Command(BaseCommand):
    help = "Cancel no-shows (25 min after start without check-in) and expire overdue cancellation requests."

    def handle(self, *args, **options):
        expired = expire_overdue_requests()
        cancelled = auto_cancel_no_shows()
        self.stdout.write(f"Expired requests: {expired} · No-shows cancelled: {cancelled}")