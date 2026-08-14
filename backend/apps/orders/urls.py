from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import (
    AddressViewSet,
    DeliveryDistanceBandViewSet,
    DepartmentUpiView,
    FulfilmentViewSet,
    OrderViewSet,
    ServiceableAreaViewSet,
)

app_name = "orders"

router = DefaultRouter()
router.register("addresses", AddressViewSet, basename="address")
router.register("fulfilments", FulfilmentViewSet, basename="fulfilment")
router.register("serviceable-areas", ServiceableAreaViewSet, basename="serviceablearea")
router.register("distance-bands", DeliveryDistanceBandViewSet, basename="distanceband")
router.register("", OrderViewSet, basename="order")

urlpatterns = [
    path("department-upi/", DepartmentUpiView.as_view(), name="department-upi"),
] + router.urls
