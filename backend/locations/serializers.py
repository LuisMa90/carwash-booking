from rest_framework import serializers
from .models import OpeningHours, Site


class OpeningHoursSerializer(serializers.ModelSerializer):
    class Meta:
        model = OpeningHours
        fields = ["weekday", "opens_at", "closes_at", "is_closed"]


class SiteSerializer(serializers.ModelSerializer):
    opening_hours = OpeningHoursSerializer(many=True, read_only=True)

    class Meta:
        model = Site
        fields = ["id", "name", "address", "bays", "timezone", "is_active", "opening_hours"]
        read_only_fields = ["id"]