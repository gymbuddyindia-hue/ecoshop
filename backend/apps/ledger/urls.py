from rest_framework.routers import DefaultRouter

from .views import CommissionRatioViewSet, LedgerEntryViewSet, PayoutViewSet

app_name = "ledger"

router = DefaultRouter()
router.register("commission-ratios", CommissionRatioViewSet, basename="commissionratio")
router.register("entries", LedgerEntryViewSet, basename="ledgerentry")
router.register("payouts", PayoutViewSet, basename="payout")

urlpatterns = router.urls
