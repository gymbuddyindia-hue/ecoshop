"""Root URL configuration.

Phase 1 exposes the Django admin (the controllers' interim control surface) and
JWT auth endpoints for the dashboard and farmer clients. Customer OTP login and
the REST API land in later phases.
"""

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from django.views.generic import RedirectView
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenRefreshView

from apps.accounts.views import (
    CustomerViewSet,
    FarmerViewSet,
    ThrottledTokenObtainPairView,
)

router = DefaultRouter()
router.register("farmers", FarmerViewSet, basename="farmer")
router.register("customers", CustomerViewSet, basename="customer")

urlpatterns = [
    # Friendly landing: send the bare host to the admin console.
    path("", RedirectView.as_view(url="/admin/", permanent=False)),
    path("admin/", admin.site.urls),
    # Mobile number + password login for everyone (§2, revised: no OTP).
    path("api/auth/token/", ThrottledTokenObtainPairView.as_view(), name="token_obtain_pair"),
    path("api/auth/token/refresh/", TokenRefreshView.as_view(), name="token_refresh"),
    path("api/auth/", include("apps.accounts.urls")),
    path("api/", include(router.urls)),
    path("api/catalogue/", include("apps.catalogue.urls")),
    path("api/listings/", include("apps.listings.urls")),
    path("api/orders/", include("apps.orders.urls")),
    path("api/ledger/", include("apps.ledger.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
