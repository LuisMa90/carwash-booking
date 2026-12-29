from rest_framework import permissions, viewsets

from core.mixins import AuditMixin, SoftDeleteMixin
from core.permissions import IsAdminOrReadOnly, is_admin
from .models import Site
from .serializers import SiteSerializer

from rest_framework.decorators import action
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError

from bookings.serializers import AvailabilityQuerySerializer
from bookings.services import available_slots
from services.models import Service


class SiteViewSet(AuditMixin, SoftDeleteMixin, viewsets.ModelViewSet):
    serializer_class = SiteSerializer
    permission_classes = [IsAdminOrReadOnly]

    def get_queryset(self):
        queryset = Site.objects.prefetch_related("opening_hours").order_by("name")
        if is_admin(self.request.user):
            return queryset
        return queryset.filter(is_active=True)

    @action(detail=True, methods=["get"], permission_classes=[AllowAny])
    def availability(self, request, pk=None):
        site = self.get_object()
        query = AvailabilityQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        service = Service.objects.filter(pk=query.validated_data["service"], is_active=True).first()
        if service is None:
            raise ValidationError({"service": "Service not found."})
        slots = available_slots(site, service, query.validated_data["date"])
        return Response({"site": site.id, "service": service.id, "slots": slots})
