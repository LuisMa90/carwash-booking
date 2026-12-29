from rest_framework import serializers
from .models import Service


class ServiceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Service
        fields = ["id", "name", "description", "duration_minutes", "price", "service_type", "is_active"]
        read_only_fields = ["id"]

    def validate_duration_minutes(self, value):
        if value < 5:
            raise serializers.ValidationError("Duration must be at least 5 minutes.")
        return value

    def validate_price(self, value):
        if value <= 0:
            raise serializers.ValidationError("Price must be greater than zero.")
        return value