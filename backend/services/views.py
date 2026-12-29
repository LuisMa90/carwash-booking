from rest_framework import viewsets

from core.mixins import AuditMixin, SoftDeleteMixin
from core.permissions import IsAdminOrReadOnly, is_admin
from .models import Service
from .serializers import ServiceSerializer


class ServiceViewSet(AuditMixin, SoftDeleteMixin, viewsets.ModelViewSet):
    serializer_class = ServiceSerializer
    permission_classes = [IsAdminOrReadOnly]

    def get_queryset(self):
        queryset = Service.objects.order_by("name")
        if is_admin(self.request.user):
            return queryset
        return queryset.filter(is_active=True)