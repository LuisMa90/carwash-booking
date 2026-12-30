from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response

from core.permissions import is_admin
from .models import Booking
from .serializers import BookingCreateSerializer, BookingSerializer
from .services import BookingError, cancel_by_admin, cancel_by_customer, create_booking, check_in, complete_service, start_service


class BookingViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin,
                     mixins.CreateModelMixin, viewsets.GenericViewSet):
    serializer_class = BookingSerializer

    def get_queryset(self):
        user = self.request.user
        queryset = Booking.objects.select_related("site", "service", "customer")
        if is_admin(user):
            return queryset
        if user.role == user.Role.SITE_STAFF:
            return queryset.filter(site__in=user.sites.all())
        return queryset.filter(customer=user)

    def create(self, request, *args, **kwargs):
        data = BookingCreateSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        params = data.validated_data
        user = request.user

        if user.role == user.Role.CUSTOMER:
            extra = {"customer": user, "source": Booking.Source.ONLINE}
        else:
            if not user.can_access_site(params["site"]):
                raise PermissionDenied("You are not assigned to this site.")
            if not params["walk_in_name"]:
                raise ValidationError({"walk_in_name": "Required for walk-in bookings."})
            extra = {"source": Booking.Source.WALK_IN}

        try:
            booking = create_booking(
                site=params["site"], service=params["service"], start_at=params["start_at"],
                payment_method=params["payment_method"], walk_in_name=params["walk_in_name"],
                walk_in_phone=params["walk_in_phone"], created_by=user, **extra,
            )
        except BookingError as error:
            raise ValidationError({"detail": str(error)})
        return Response(BookingSerializer(booking).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        booking = self.get_object()
        try:
            if is_admin(request.user):
                cancel_by_admin(booking, request.user)
            elif request.user.role == request.user.Role.CUSTOMER:
                cancel_by_customer(booking, request.user)
            else:
                raise PermissionDenied("Site staff must request a cancellation.")
        except BookingError as error:
            raise ValidationError({"detail": str(error)})
        return Response(BookingSerializer(booking).data)

    def _staff_action(self, request, func, **kwargs):
        if request.user.role == request.user.Role.CUSTOMER:
            raise PermissionDenied("Only site staff can do this.")
        booking = self.get_object()
        try:
            func(booking, request.user, **kwargs)
        except BookingError as error:
            raise ValidationError({"detail": str(error)})
        return Response(BookingSerializer(booking).data)

    @action(detail=True, methods=["post"], url_path="check-in")
    def check_in(self, request, pk=None):
        return self._staff_action(request, check_in)

    @action(detail=True, methods=["post"])
    def start(self, request, pk=None):
        return self._staff_action(request, start_service)

    @action(detail=True, methods=["post"])
    def complete(self, request, pk=None):
        is_paid = request.data.get("is_paid")
        return self._staff_action(
            request, complete_service, is_paid=None if is_paid is None else bool(is_paid)
        )