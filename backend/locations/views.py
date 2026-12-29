from rest_framework import permissions, viewsets

from core.mixins import AuditMixin, SoftDeleteMixin
from core.permissions import IsAdminOrReadOnly, is_admin
from .models import Site
from .serializers import SiteSerializer


class SiteViewSet(AuditMixin, SoftDeleteMixin, viewsets.ModelViewSet):
    serializer_class = SiteSerializer
    permission_classes = [IsAdminOrReadOnly]

    def get_queryset(self):
        queryset = Site.objects.prefetch_related("opening_hours").order_by("name")
        if is_admin(self.request.user):
            return queryset
        return queryset.filter(is_active=True)
