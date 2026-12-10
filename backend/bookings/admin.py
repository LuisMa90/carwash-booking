from django.contrib import admin
from .models import Booking, CancellationRequest, CancellationRequestReason


@admin.register(CancellationRequestReason)
class CancellationRequestReasonAdmin(admin.ModelAdmin):
    list_display = ["name", "is_active"]
    list_filter = ["is_active"]


@admin.register(CancellationRequest)
class CancellationRequestAdmin(admin.ModelAdmin):
    list_display = ["booking", "reason", "requested_by", "status", "reviewed_by", "reviewed_at"]
    list_filter = ["status", "reason"]