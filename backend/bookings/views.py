from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response

from core.permissions import is_admin
from . import services as booking_services
from .models import Booking, CancellationRequest
from .serializers import (
    BookingCreateSerializer,
    BookingSerializer,
    CancellationRequestCreateSerializer,
    CancellationRequestSerializer,
)
from .services import BookingError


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
            booking = booking_services.create_booking(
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
                booking_services.cancel_by_admin(booking, request.user)
            elif request.user.role == request.user.Role.CUSTOMER:
                booking_services.cancel_by_customer(booking, request.user)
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
        return self._staff_action(request, booking_services.check_in)

    @action(detail=True, methods=["post"])
    def start(self, request, pk=None):
        return self._staff_action(request, booking_services.start_service)

    @action(detail=True, methods=["post"])
    def complete(self, request, pk=None):
        is_paid = request.data.get("is_paid")
        return self._staff_action(
            request, booking_services.complete_service, is_paid=None if is_paid is None else bool(is_paid)
        )

    @action(detail=True, methods=["post"], url_path="cancellation-request")
    def cancellation_request(self, request, pk=None):
        if request.user.role != request.user.Role.SITE_STAFF:
            raise PermissionDenied("Only site staff can request a cancellation.")
        booking = self.get_object()
        data = CancellationRequestCreateSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        try:
            created = booking_services.request_cancellation(booking, request.user, **data.validated_data)
        except BookingError as error:
            raise ValidationError({"detail": str(error)})
        return Response(CancellationRequestSerializer(created).data, status=status.HTTP_201_CREATED)


class CancellationRequestViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin,
                                 viewsets.GenericViewSet):
    serializer_class = CancellationRequestSerializer

    def get_queryset(self):
        user = self.request.user
        queryset = CancellationRequest.objects.select_related("booking", "reason").order_by("-created_at")
        if is_admin(user):
            status_filter = self.request.query_params.get("status")
            return queryset.filter(status=status_filter) if status_filter else queryset
        if user.role == user.Role.SITE_STAFF:
            return queryset.filter(booking__site__in=user.sites.all())
        return queryset.none()

    def _admin_review(self, request, func):
        if not is_admin(request.user):
            raise PermissionDenied("Only admins can review cancellation requests.")
        cancellation_request = self.get_object()
        try:
            func(cancellation_request, request.user)
        except BookingError as error:
            raise ValidationError({"detail": str(error)})
        return Response(CancellationRequestSerializer(cancellation_request).data)

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        return self._admin_review(request, booking_services.approve_request)

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        return self._admin_review(request, booking_services.reject_request)