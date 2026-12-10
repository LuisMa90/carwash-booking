from datetime import time

from django.core.management.base import BaseCommand

from bookings.models import CancellationRequestReason
from locations.models import OpeningHours, Site
from services.models import Service


class Command(BaseCommand):
    help = "Load demo data: sites, opening hours, services and cancellation reasons."

    def handle(self, *args, **options):
        site, _ = Site.objects.get_or_create(
            name="Blanchestown", defaults={"address": "Unit 625, Car Park, Blanchardstown Centre, Dublin 15, D15 W1YH, Irlanda", "bays": 2}
        )
        for weekday in range(7):
            OpeningHours.objects.get_or_create(
                site=site,
                weekday=weekday,
                defaults={
                    "opens_at": time(9, 0),
                    "closes_at": time(17, 0),
                    "is_closed": weekday == 6,
                },
            )

        for name, minutes, price in [
            ("Wash and polish car", 30, 25),
            ("Bronze car", 60, 55),
            ("Interior detail", 60, 100),
        ]:
            Service.objects.get_or_create(
                name=name, defaults={"duration_minutes": minutes, "price": price}
            )

        for reason in ["Walk-in served by mistake", "Equipment failure", "Weather", "Staff shortage"]:
            CancellationRequestReason.objects.get_or_create(name=reason)

        self.stdout.write(self.style.SUCCESS("Demo data loaded."))