
from django.contrib import admin
from django.urls import path, include
from rest_framework.routers import DefaultRouter

from locations.views import SiteViewSet
from services.views import ServiceViewSet
from bookings.views import BookingViewSet, CancellationRequestViewSet

router = DefaultRouter()
router.register("sites", SiteViewSet, basename="site")
router.register("services", ServiceViewSet, basename="service")
router.register("bookings", BookingViewSet, basename="booking")
router.register("cancellation-requests", CancellationRequestViewSet, basename="cancellation-request")

urlpatterns = [
    path('admin/', admin.site.urls),
    path("api/auth/", include("accounts.urls")),
    path("api/", include(router.urls)),
]
