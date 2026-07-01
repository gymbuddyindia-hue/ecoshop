from rest_framework.routers import DefaultRouter

from .views import (
    AddressViewSet,
    FulfilmentViewSet,
    OrderViewSet,
    ServiceableAreaViewSet,
)

app_name = "orders"

router = DefaultRouter()
router.register("addresses", AddressViewSet, basename="address")
router.register("fulfilments", FulfilmentViewSet, basename="fulfilment")
router.register("serviceable-areas", ServiceableAreaViewSet, basename="serviceablearea")
router.register("", OrderViewSet, basename="order")

urlpatterns = router.urls
