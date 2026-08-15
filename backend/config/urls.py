"""Root URL configuration.

Phase 1 exposes the Django admin (the controllers' interim control surface) and
JWT auth endpoints for the dashboard and farmer clients. Customer OTP login and
the REST API land in later phases.
"""

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path, re_path
from django.views.generic import RedirectView, TemplateView
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenRefreshView

from apps.accounts.views import (
    ControllerViewSet,
    CustomerViewSet,
    FarmerViewSet,
    ThrottledTokenObtainPairView,
)
from apps.filestore.assetlinks import assetlinks
from apps.filestore.views import serve_stored_file

from .health import healthz

router = DefaultRouter()
router.register("controllers", ControllerViewSet, basename="controller")
router.register("farmers", FarmerViewSet, basename="farmer")
router.register("customers", CustomerViewSet, basename="customer")

urlpatterns = [
    # Public, unauthenticated, and touches the database on purpose: an uptime
    # monitor pointed at the home page would stay green through a database
    # outage, because the dashboard is a static bundle.
    path("healthz/", healthz, name="healthz"),
    path("admin/", admin.site.urls),
    # Mobile number + password login for everyone (§2, revised: no OTP).
    path("api/auth/token/", ThrottledTokenObtainPairView.as_view(), name="token_obtain_pair"),
    path("api/auth/token/refresh/", TokenRefreshView.as_view(), name="token_refresh"),
    path("api/auth/", include("apps.accounts.urls")),
    path("api/", include(router.urls)),
    path("api/catalogue/", include("apps.catalogue.urls")),
    path("api/listings/", include("apps.listings.urls")),
    path("api/orders/", include("apps.orders.urls")),
    path("api/approvals/", include("apps.approvals.urls")),
    path("api/ledger/", include("apps.ledger.urls")),
    path("api/notifications/", include("apps.notifications.urls")),
    # Public privacy policy (required for the Play Store listing). Same-origin,
    # so the URL is https://<your-domain>/privacy/.
    path("privacy/", TemplateView.as_view(template_name="privacy.html"), name="privacy"),
    # Ties the Play Store app to this site so it opens without a browser
    # toolbar. Must sit above the SPA catch-all, which would otherwise answer
    # this path with index.html and quietly break app verification.
    path(
        ".well-known/assetlinks.json",
        assetlinks,
        name="assetlinks",
    ),
    # PWA service worker, served from the root so its scope covers the whole app.
    path(
        "sw.js",
        TemplateView.as_view(template_name="sw.js", content_type="application/javascript"),
        name="service-worker",
    ),
    # Serve DB-stored uploaded files (listing photos) when USE_DB_FILE_STORAGE
    # is on. Public: product images the apps load directly.
    re_path(r"^files/(?P<name>.+)$", serve_stored_file, name="stored-file"),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

if settings.SERVE_DASHBOARD:
    # Same-origin SPA: index.html at / and for every client-side route
    # (/listings, /reports, ...). API/admin/static/media keep their prefixes.
    urlpatterns += [
        path("", TemplateView.as_view(template_name="index.html"), name="dashboard"),
        re_path(
            r"^(?!api/|admin/|static/|media/|privacy/|files/|sw\.js).*$",
            TemplateView.as_view(template_name="index.html"),
        ),
    ]
else:
    # No dashboard build present (typical dev): land on the admin console.
    urlpatterns.append(path("", RedirectView.as_view(url="/admin/", permanent=False)))
