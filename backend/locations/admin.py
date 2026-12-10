from django.contrib import admin
from .models import Site,OpeningHours

@admin.register(Site)
class SiteAdmin(admin.ModelAdmin):
    list_display = ["name","address","bays","timezone","is_active"]
    list_filter =["name"]
    search_fields = ["name","address"]

@admin.register(OpeningHours)
class OpeningHoursAdmin(admin.ModelAdmin):
    list_display = ["site", "weekday", "opens_at", "closes_at", "is_closed"]
    list_filter = ["site", "opens_at"]
    search_fields = ["site", "opens_at"]    

