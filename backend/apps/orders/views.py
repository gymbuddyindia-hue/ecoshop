"""Orders API (blueprint §3, §6).

- Addresses: a customer manages their own.
- Orders: a customer checks out (cart -> order split per seller) and views own
  orders; controllers see all.
- Fulfilments: a farmer sees and updates delivery status on their own slices and
  sees the minimal customer details needed to deliver; controllers see all and
  may also assign a deliverer.
"""

from __future__ import annotations

from django.db import transaction
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import (
    CanPlaceOrders,
    IsController,
    IsControllerOrReadOnly,
)
from apps.ledger.services import record_payment_confirmed

from .models import (
    Address,
    DeliveryDistanceBand,
    DeliveryStatus,
    DepartmentUpi,
    Fulfilment,
    Order,
    PaymentMode,
    PaymentStatus,
    ServiceableArea,
)
from .serializers import (
    AddressSerializer,
    CheckoutSerializer,
    DeliveryDistanceBandSerializer,
    DepartmentUpiSerializer,
    OrderSerializer,
    SellerFulfilmentSerializer,
    ServiceableAreaSerializer,
    VoidOrderSerializer,
)
from .services import create_order, release_order_to_sellers, void_order

# Fields a farmer may change on their own fulfilment (no deliverer assignment).
FARMER_UPDATABLE_FIELDS = {"delivery_status"}
CONTROLLER_ORDER_ACTIONS = {"collect_cash", "confirm_payment", "approve", "void"}


class DeliveryDistanceBandViewSet(viewsets.ModelViewSet):
    """The department's distance pricing table.

    Readable by any signed-in user so the app can show what a delivery will
    cost before checkout; only controllers may change the prices.
    """

    queryset = DeliveryDistanceBand.objects.all()
    serializer_class = DeliveryDistanceBandSerializer
    permission_classes = [IsControllerOrReadOnly]


class ServiceableAreaViewSet(viewsets.ModelViewSet):
    """Delivery pincodes. Any authenticated user may read the list (the app checks
    it); only controllers add, edit, or remove areas."""

    queryset = ServiceableArea.objects.all()
    serializer_class = ServiceableAreaSerializer
    permission_classes = [IsControllerOrReadOnly]


class DepartmentUpiView(APIView):
    """The department's UPI details (§6 money flow: everything is paid to the
    department first; farmer shares are settled from the ledger afterwards).

    GET: any authenticated user — the farmer app renders this as the QR the
    customer scans at delivery for COD-UPI orders.
    PUT: controllers set/update the VPA from the dashboard.
    """

    def get_permissions(self):
        if self.request.method == "PUT":
            return [IsController()]
        return [IsAuthenticated()]

    def get(self, request):
        return Response(DepartmentUpiSerializer(DepartmentUpi.load()).data)

    def put(self, request):
        serializer = DepartmentUpiSerializer(DepartmentUpi.load(), data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class AddressViewSet(viewsets.ModelViewSet):
    """A customer's own delivery addresses.

    They may keep several and choose per order at checkout; one is marked the
    default so checkout opens on the right one. This viewset is the only writer
    of that flag, which is how "at most one default" stays true.
    """

    serializer_class = AddressSerializer
    permission_classes = [CanPlaceOrders]

    def get_queryset(self):
        return Address.objects.filter(customer=self.request.user, is_archived=False)

    def perform_create(self, serializer):
        # The first address a customer saves is their default; there is nothing
        # else it could be, and it saves them a second step at checkout.
        first = not self.get_queryset().exists()
        serializer.save(customer=self.request.user, is_default=first)

    def perform_destroy(self, instance):
        """Remove an address from the customer's list.

        An address a past order was delivered to cannot actually be deleted:
        Order.address is PROTECTed, because where an order went is a record the
        department has to keep. Deleting it outright would raise a database
        error in the customer's face, so it is archived instead. It disappears
        from their address book and from checkout, and the order it belongs to
        still shows it.
        """
        was_default = instance.is_default
        if instance.orders.exists():
            instance.is_archived = True
            instance.is_default = False
            instance.save(update_fields=["is_archived", "is_default"])
        else:
            instance.delete()

        # Never leave a customer with addresses but no default, or checkout would
        # open on nothing. The most recently added takes over.
        if was_default:
            replacement = self.get_queryset().first()
            if replacement is not None:
                replacement.is_default = True
                replacement.save(update_fields=["is_default"])

    @action(detail=True, methods=["post"], url_path="set-default")
    def set_default(self, request, pk=None):
        """Make this the address checkout offers first."""
        address = self.get_object()
        with transaction.atomic():
            Address.objects.filter(customer=request.user, is_default=True).exclude(
                pk=address.pk
            ).update(is_default=False)
            # get_queryset already excludes archived rows, so an archived address
            # can never be reached here and made the default again.
            address.is_default = True
            address.save(update_fields=["is_default"])
        return Response(AddressSerializer(address).data)


class OrderViewSet(
    mixins.CreateModelMixin,
    mixins.RetrieveModelMixin,
    mixins.ListModelMixin,
    viewsets.GenericViewSet,
):
    def get_permissions(self):
        # Customers and farmers place orders; payment confirmation is
        # controller-only; viewing is own-orders or controller-all.
        if self.action == "create":
            return [CanPlaceOrders()]
        if self.action in CONTROLLER_ORDER_ACTIONS:
            return [IsController()]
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
        if user.is_customer or user.is_farmer:
            # Orders this person BOUGHT. A farmer's selling side is a different
            # thing entirely and lives on the fulfilments endpoint, so the two
            # never blur together: this list is only ever their own shopping.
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
            fulfilment_method=serializer.validated_data["fulfilment_method"],
        )
        return Response(OrderSerializer(order).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        """Release an order to its sellers.

        Until a controller does this the order is invisible to the farmers in
        it: the department sees every order first. Any controller may approve,
        and the one who did is recorded on the order.
        """
        order = self.get_object()
        released = release_order_to_sellers(order, approved_by=request.user)
        if not released:
            return Response(
                {"detail": "This order has already been approved."},
                status=status.HTTP_409_CONFLICT,
            )
        # Re-read it. The release updates the fulfilments through a queryset,
        # which leaves the copy prefetched by get_object() holding the old
        # statuses; serializing that would answer "still needs approval" to the
        # controller who just approved it.
        fresh = self.get_queryset().get(pk=order.pk)
        return Response(OrderSerializer(fresh).data)

    @action(detail=True, methods=["post"])
    def void(self, request, pk=None):
        """Write an order off: a prank, a mistake, or a scam.

        The order is kept and marked, never deleted, so the department can show
        what was cancelled and by whom. Undelivered stock goes back on sale, and
        the order leaves every money report.
        """
        order = self.get_object()
        serializer = VoidOrderSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        void_order(order, voided_by=request.user, reason=serializer.validated_data["reason"])
        # Re-read: the fulfilments were cancelled through a queryset, so the copy
        # loaded above still holds their old statuses.
        fresh = self.get_queryset().get(pk=order.pk)
        return Response(OrderSerializer(fresh).data)

    # --- Money-confirmed events (§6). Razorpay capture will later call the same
    # confirm_payment path via a webhook. ---

    @action(detail=True, methods=["post"])
    def collect_cash(self, request, pk=None):
        """COD-cash: mark cash collected at the door — awaiting deposit, not yet
        in the ledger (§6, §8). The ledger row is written only on reconcile."""
        order = self.get_object()
        if order.is_void:
            return Response(
                {"detail": "This order has been voided. No money is due on it."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if order.payment_mode != PaymentMode.COD_CASH:
            return Response(
                {"detail": "Only COD-cash orders have a cash-collection step."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        order.payment_status = PaymentStatus.AWAITING_DEPOSIT
        order.save(update_fields=["payment_status"])
        return Response(OrderSerializer(order).data)

    @action(detail=True, methods=["post"])
    def confirm_payment(self, request, pk=None):
        """Money confirmed (prepaid captured / UPI confirmed / cash reconciled):
        write the immutable ledger entries and settle the order's status."""
        order = self.get_object()
        if order.is_void:
            return Response(
                {"detail": "This order has been voided. No money is due on it."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        entries = record_payment_confirmed(
            order, payment_ref=request.data.get("payment_ref", "")
        )
        order.payment_status = (
            PaymentStatus.RECONCILED
            if order.payment_mode == PaymentMode.COD_CASH
            else PaymentStatus.CAPTURED
        )
        order.save(update_fields=["payment_status"])
        return Response(
            {
                "order": OrderSerializer(order).data,
                "ledger_entries_written": len(entries),
            }
        )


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
            # A farmer sees their own slices, but never one the office has not
            # approved yet: an unapproved order is not their work, and telling
            # them about it early is exactly what approval exists to prevent.
            return qs.filter(seller=user).exclude(
                delivery_status=DeliveryStatus.AWAITING_APPROVAL
            )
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
