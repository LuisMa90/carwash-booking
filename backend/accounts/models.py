from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    class Role(models.TextChoices):
        CUSTOMER = "customer", "Customer"
        SITE_STAFF = "site_staff", "Site staff"
        ADMIN = "admin", "Admin"

    role = models.CharField(max_length=20, choices=Role.choices, default=Role.CUSTOMER)
    sites = models.ManyToManyField("locations.Site", blank=True, related_name="staff")

    def can_access_site(self, site):
        if self.role == self.Role.ADMIN:
            return True
        return self.sites.filter(pk=site.pk).exists()
