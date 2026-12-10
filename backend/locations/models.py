from django.db import models
from core.models import BaseModel


class Site(BaseModel):
    name = models.CharField(max_length=120)
    address = models.CharField(max_length=255)
    bays = models.PositiveSmallIntegerField(default=1)
    timezone = models.CharField(max_length=50, default="America/Chihuahua")
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return self.name


class OpeningHours(BaseModel):
    class Weekday(models.IntegerChoices):
        MONDAY = 0, "Monday"
        TUESDAY = 1, "Tuesday"
        WEDNESDAY = 2, "Wednesday"
        THURSDAY = 3, "Thursday"
        FRIDAY = 4, "Friday"
        SATURDAY = 5, "Saturday"
        SUNDAY = 6, "Sunday"

    site = models.ForeignKey(Site, on_delete=models.CASCADE, related_name="opening_hours")
    weekday = models.IntegerField(choices=Weekday.choices)
    opens_at = models.TimeField(null=True, blank=True)
    closes_at = models.TimeField(null=True, blank=True)
    is_closed = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["site", "weekday"], name="unique_site_weekday")
        ]