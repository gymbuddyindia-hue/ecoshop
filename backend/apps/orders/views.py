"""Orders API (blueprint §3, §6).

- Addresses: a customer manages their own.
- Orders: a customer checks out (cart -> order split per seller) and views own
  orders; controllers see all.
- Fulfilments: a farmer sees and updates delivery status on their own slices and
  sees the minimal customer details needed to deliver; controllers see all and
  may also assign a deliverer.
"""

from __future__ import annotations

from rest_framework import mixins, status, viewsets
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.accounts.permissions import IsCustomer

from .models import Address, Fulfilment, Order
from .serializers import (
    AddressSerializer,
    CheckoutSerializer,
    OrderSerializer,
    SellerFulfilmentSerializer,
)
from .services import create_order

# Fields a farmer may change on their own fulfilment (no deliverer assignment).
FARMER_UPDATABLE_FIELDS = {"delivery_status"}


class AddressViewSet(viewsets.ModelViewSet):
    serializer_class = AddressSerializer
    permission_classes = [IsCustomer]

    def get_queryset(self):
        return Address.objects.filter(customer=self.request.user)

    def perform_create(self, serializer):
        serializer.save(customer=self.request.user)


class OrderViewSet(
    mixins.CreateModelMixin,
    mixins.RetrieveModelMixin,
    mixins.ListModelMixin,
    viewsets.GenericViewSet,
):
    def get_permissions(self):
        # Only customers place orders; viewing is customer-own or controller-all.
        if self.action == "create":
            return [IsCustomer()]
        return [IsAuthenticated()]

    def get_serializer_class(self):
        if self.action == "create":
            return CheckoutSerializer
        return OrderSerializer

    def get_queryset(self):
        user = self.request.user
        qs = Order.objects.select_related("customer", "address").prefetch_related(
            "fulfilments__items__listing__catalogue_item",
            "fulfilments__items__listing__unit",
        )
        if user.is_controller:
            return qs
        if user.is_customer:
            return qs.filter(customer=user)
        return qs.none()

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        order = create_order(
            customer=request.user,
            address=serializer.validated_data["address"],
            payment_mode=serializer.validated_data["payment_mode"],
            items=serializer.validated_data["items"],
        )
        return Response(OrderSerializer(order).data, status=status.HTTP_201_CREATED)


class FulfilmentViewSet(
    mixins.RetrieveModelMixin,
    mixins.ListModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    serializer_class = SellerFulfilmentSerializer
    permission_classes = [IsAuthenticated]
    http_method_names = ["get", "patch", "head", "options"]

    def get_queryset(self):
        user = self.request.user
        qs = Fulfilment.objects.select_related(
            "order", "order__customer", "order__address", "seller"
        ).prefetch_related("items__listing__catalogue_item", "items__listing__unit")
        if user.is_controller:
            return qs
        if user.is_farmer:
            return qs.filter(seller=user)
        return qs.none()

    def update(self, request, *args, **kwargs):
        # Farmers may only change delivery status, never the deliverer assignment.
        if request.user.is_farmer:
            extra = set(request.data.keys()) - FARMER_UPDATABLE_FIELDS
            if extra:
                return Response(
                    {"detail": f"Farmers may only update: {sorted(FARMER_UPDATABLE_FIELDS)}."},
                    status=status.HTTP_403_FORBIDDEN,
                )
        return super().update(request, *args, **kwargs)
