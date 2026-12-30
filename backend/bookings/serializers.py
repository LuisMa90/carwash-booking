from rest_framework import serializers
from .models import Booking, CancellationRequest, CancellationRequestReason


class BookingSerializer(serializers.ModelSerializer):
    is_late_arrival = serializers.BooleanField(read_only=True)
    class Meta:
        model = Booking
        fields = [
            "id", "site", "service", "customer", "walk_in_name", "start_at", "end_at",
            "status", "source", "payment_method", "is_paid", "arrived_at",
            "cancellation_reason", "cancelled_at","arrived_at", "is_late_arrival",
        ]
        read_only_fields = fields


class BookingCreateSerializer(serializers.Serializer):
    site = serializers.PrimaryKeyRelatedField(queryset=Booking._meta.get_field("site").related_model.objects.all())
    service = serializers.PrimaryKeyRelatedField(queryset=Booking._meta.get_field("service").related_model.objects.all())
    start_at = serializers.DateTimeField()
    payment_method = serializers.ChoiceField(
        choices=[Booking.PaymentMethod.CASH, Booking.PaymentMethod.CARD],
        default=Booking.PaymentMethod.CASH,
    )
    walk_in_name = serializers.CharField(required=False, allow_blank=True, default="")
    walk_in_phone = serializers.CharField(required=False, allow_blank=True, default="")


class AvailabilityQuerySerializer(serializers.Serializer):
    service = serializers.IntegerField()
    date = serializers.DateField()

class CancellationRequestSerializer(serializers.ModelSerializer):
    reason_name = serializers.CharField(source="reason.name", read_only=True)

    class Meta:
        model = CancellationRequest
        fields = [
            "id", "booking", "requested_by", "reason", "reason_name", "comment",
            "status", "reviewed_by", "reviewed_at", "created_at",
        ]
        read_only_fields = fields


class CancellationRequestCreateSerializer(serializers.Serializer):
    reason = serializers.PrimaryKeyRelatedField(
        queryset=CancellationRequestReason.objects.filter(is_active=True)
    )
    comment = serializers.CharField(required=False, allow_blank=True, default="")