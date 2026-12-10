from django.contrib import admin
from .models import Service

@admin.register(Service)
class ServiceAdmin(admin.ModelAdmin):
    list_display = ["name", "description", "duration_minutes", "price", "service_type", "is_active"]
    list_filter = ["price"]
    search_fields = ["name", "price"]