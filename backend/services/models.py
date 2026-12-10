from django.db import models
from core.models import BaseModel


class Service(BaseModel):
    class ServiceType(models.TextChoices):
        ON_SITE = "on_site", "On site"
        AT_HOME = "at_home", "At home"

    name = models.CharField(max_length=120)
    description = models.TextField(blank=True)
    duration_minutes = models.PositiveIntegerField()
    price = models.DecimalField(max_digits=10, decimal_places=2)
    service_type = models.CharField(max_length=10, choices=ServiceType.choices, default=ServiceType.ON_SITE)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return self.name