from rest_framework.routers import DefaultRouter

from .views import CommissionRatioViewSet, LedgerEntryViewSet

app_name = "ledger"

router = DefaultRouter()
router.register("commission-ratios", CommissionRatioViewSet, basename="commissionratio")
router.register("entries", LedgerEntryViewSet, basename="ledgerentry")

urlpatterns = router.urls
