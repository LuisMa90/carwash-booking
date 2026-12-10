from django.contrib import admin
from .models import User

@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    list_display = ["role","username"]
    list_filter  = ["role"]
    search_fields = ["role"]
