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
from apps.approvals.gate import (
    ApprovalAction,
    GuardedAction,
    needs_primary_approval,
    record_done,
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
    QuoteResultSerializer,
    QuoteSerializer,
    SellerFulfilmentSerializer,
    ServiceableAreaSerializer,
    UndoDeliverySerializer,
    VoidOrderSerializer,
)
from .services import (
    cancel_own_order,
    create_order,
    quote_order,
    release_order_to_sellers,
    void_order,
)
# Aliased: the viewset has an action of the same name, and the two reading alike
# in one file is a trap for whoever edits it next.
from .services import undo_delivery as undo_delivery_service

# Fields a farmer may change on their own fulfilment (no deliverer assignment).
FARMER_UPDATABLE_FIELDS = {"delivery_status"}

# The steps that make sense for each kind of job. Delivered is the end of both:
# it is the moment the produce reached the customer, however it travelled, and
# every money and payout rule already keys off it.
DELIVERY_STATUSES = {
    DeliveryStatus.PENDING,
    DeliveryStatus.ASSIGNED,
    DeliveryStatus.OUT_FOR_DELIVERY,
    DeliveryStatus.DELIVERED,
    DeliveryStatus.CANCELLED,
}
COLLECTION_STATUSES = {
    DeliveryStatus.PENDING,
    DeliveryStatus.READY_TO_COLLECT,
    DeliveryStatus.DELIVERED,
    DeliveryStatus.CANCELLED,
}
CONTROLLER_ORDER_ACTIONS = {"collect_cash", "confirm_payment", "approve", "void"}

# The two fields on a pincode that decide what a customer pays.
AREA_CHARGE_FIELDS = ("minimum_order_value", "delivery_charge")
# Everything the delivery-terms form saves, kept together on a pending request.
AREA_PAYLOAD_FIELDS = AREA_CHARGE_FIELDS + ("latitude", "longitude")


def _area_payload(validated: dict) -> dict:
    """The pincode's delivery terms as plain JSON, for a pending request."""
    return {
        name: None if validated[name] is None else str(validated[name])
        for name in AREA_PAYLOAD_FIELDS
        if name in validated
    }
# Everything that defines one distance charge, stored on a pending request so it
# can be applied unchanged whenever the Primary Controller gets to it.
BAND_PAYLOAD_FIELDS = (
    "from_km",
    "to_km",
    "minimum_order_value",
    "delivery_charge",
    "is_active",
)


def _band_payload(validated: dict) -> dict:
    """The band's fields as plain JSON, ready to sit in a pending request."""
    payload: dict = {}
    for name in BAND_PAYLOAD_FIELDS:
        if name not in validated:
            continue
        value = validated[name]
        payload[name] = value if isinstance(value, bool) or value is None else str(value)
    return payload


def _band_range(payload: dict) -> str:
    upper = payload.get("to_km")
    return f"{payload.get('from_km', '?')} to {upper} km" if upper else (
        f"{payload.get('from_km', '?')} km and above"
    )


def _describe_band(payload: dict) -> str:
    return (
        f"{_band_range(payload)}, free over Rs "
        f"{payload.get('minimum_order_value', '0')}, otherwise Rs "
        f"{payload.get('delivery_charge', '0')}"
    )


def _area_charge_changes(area, validated: dict) -> dict:
    """The charge fields this edit actually changes, if any."""
    return {
        name: validated[name]
        for name in AREA_CHARGE_FIELDS
        if name in validated and validated[name] != getattr(area, name)
    }


def _describe_area_charges(changes: dict) -> str:
    parts = []
    if "minimum_order_value" in changes:
        parts.append(f"free over Rs {changes['minimum_order_value']}")
    if "delivery_charge" in changes:
        parts.append(f"otherwise Rs {changes['delivery_charge']}")
    return ", ".join(parts)


class DeliveryDistanceBandViewSet(viewsets.ModelViewSet):
    """The department's distance pricing table.

    Readable by any signed-in user so the app can show what a delivery will
    cost before checkout; only controllers may change the prices.

    What a delivery costs is the department's money and the customer's, so every
    change here needs the Primary Controller. Another controller's edit is filed
    as a request and nothing moves until it is allowed.
    """

    queryset = DeliveryDistanceBand.objects.all()
    serializer_class = DeliveryDistanceBandSerializer
    permission_classes = [IsControllerOrReadOnly]

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payload = _band_payload(serializer.validated_data)
        guarded = GuardedAction(
            action=ApprovalAction.BAND_CREATE,
            summary=f"Add a distance charge: {_describe_band(payload)}.",
            target_label=_band_range(payload),
            payload=payload,
        )
        if (blocked := needs_primary_approval(request, guarded)) is not None:
            return blocked
        self.perform_create(serializer)
        record_done(request, guarded)
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    def update(self, request, *args, **kwargs):
        band = self.get_object()
        serializer = self.get_serializer(band, data=request.data, partial=kwargs.get("partial", False))
        serializer.is_valid(raise_exception=True)
        payload = _band_payload(serializer.validated_data)
        guarded = GuardedAction(
            action=ApprovalAction.BAND_UPDATE,
            target_id=band.pk,
            target_label=str(band),
            summary=f"Change the distance charge {band} to {_describe_band(payload)}.",
            payload=payload,
        )
        if (blocked := needs_primary_approval(request, guarded)) is not None:
            return blocked
        self.perform_update(serializer)
        record_done(request, guarded)
        return Response(serializer.data)

    def destroy(self, request, *args, **kwargs):
        band = self.get_object()
        guarded = GuardedAction(
            action=ApprovalAction.BAND_DELETE,
            target_id=band.pk,
            target_label=str(band),
            summary=(
                f"Remove the distance charge {band}. Orders over that distance "
                "fall back to the pincode's own terms."
            ),
        )
        if (blocked := needs_primary_approval(request, guarded)) is not None:
            return blocked
        self.perform_destroy(band)
        record_done(request, guarded)
        return Response(status=status.HTTP_204_NO_CONTENT)


class ServiceableAreaViewSet(viewsets.ModelViewSet):
    """Delivery pincodes. Any authenticated user may read the list (the app checks
    it); only controllers add, edit, or remove areas.

    Two things here need the Primary Controller: removing a pincode, which stops
    everyone there from ordering, and changing what delivery costs to it. Adding
    a pincode, renaming it, correcting its coordinates and pausing it stay
    immediate, because none of those takes money or service away from anyone
    without it being obvious.
    """

    queryset = ServiceableArea.objects.all()
    serializer_class = ServiceableAreaSerializer
    permission_classes = [IsControllerOrReadOnly]

    def update(self, request, *args, **kwargs):
        area = self.get_object()
        serializer = self.get_serializer(area, data=request.data, partial=kwargs.get("partial", False))
        serializer.is_valid(raise_exception=True)

        changes = _area_charge_changes(area, serializer.validated_data)
        if not changes:
            return super().update(request, *args, **kwargs)

        guarded = GuardedAction(
            action=ApprovalAction.AREA_CHARGES,
            target_id=area.pk,
            target_label=str(area),
            summary=(
                f"Change delivery charges for pincode {area.pincode}: "
                f"{_describe_area_charges(changes)}."
            ),
            # The whole edit, not only the charges: the dashboard saves a
            # pincode's terms and its coordinates in one form, and applying half
            # of it later would quietly drop the rest.
            payload=_area_payload(serializer.validated_data),
        )
        if (blocked := needs_primary_approval(request, guarded)) is not None:
            return blocked
        self.perform_update(serializer)
        record_done(request, guarded)
        return Response(serializer.data)

    def destroy(self, request, *args, **kwargs):
        area = self.get_object()
        guarded = GuardedAction(
            action=ApprovalAction.AREA_DELETE,
            target_id=area.pk,
            target_label=str(area),
            summary=(
                f"Remove pincode {area.pincode}. Customers there can no longer "
                "place an order."
            ),
        )
        if (blocked := needs_primary_approval(request, guarded)) is not None:
            return blocked
        self.perform_destroy(area)
        record_done(request, guarded)
        return Response(status=status.HTTP_204_NO_CONTENT)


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
        # Quoting is part of buying, so it is limited to the people who can buy.
        # It reads someone's cart and address, which is not a controller's
        # business, and answering it for anyone signed in would let any account
        # probe the delivery pricing against any pincode.
        # Buying, and the three things only a buyer does. Cancelling is theirs
        # because it is their own order and nobody else has been told about it
        # yet; the office's equivalent is void, which is a different decision
        # with a different name and a different guard.
        if self.action in {"create", "quote", "cancel"}:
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

    @action(detail=False, methods=["post"])
    def quote(self, request):
        """What this cart would cost, delivery included, before committing.

        Read-only. It exists so the checkout screen can show a total that is
        actually the total: the delivery charge on a farmer's produce depends
        on how far that farmer is from the customer, which only the server
        knows, and a screen that leaves it out sends someone to the door
        expecting to pay less than they owe.
        """
        serializer = QuoteSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        quote = quote_order(
            customer=request.user,
            address=serializer.validated_data["address"],
            items=serializer.validated_data["items"],
            fulfilment_method=serializer.validated_data["fulfilment_method"],
        )
        return Response(QuoteResultSerializer(quote).data)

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

    @action(detail=True, methods=["post"], url_path="cancel")
    def cancel(self, request, pk=None):
        """A customer calling off their own order before the office approves it.

        Their own order only, and only while no seller has been told. After
        that it is the office's decision, because a farmer may already have
        picked the produce.
        """
        order = self.get_object()
        cancel_own_order(order, customer=request.user)
        fresh = self.get_queryset().get(pk=order.pk)
        return Response(OrderSerializer(fresh).data)

    @action(detail=True, methods=["post"])
    def void(self, request, pk=None):
        """Write an order off: a prank, a mistake, or a scam.

        The order is kept and marked, never deleted, so the department can show
        what was cancelled and by whom. Undelivered stock goes back on sale, and
        the order leaves every money report. It works on a delivered and paid
        order too, which is the point: a delivery recorded that never happened
        has to be correctable.

        Because it takes a sale out of the department's books, only the Primary
        Controller can do it. Another controller's click becomes a request they
        have to allow.
        """
        order = self.get_object()
        serializer = VoidOrderSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        reason = serializer.validated_data["reason"]

        guarded = GuardedAction(
            action=ApprovalAction.ORDER_VOID,
            target_id=order.pk,
            target_label=f"Order #{order.pk}",
            summary=f"Write off order #{order.pk} (Rs {order.total}).",
            reason=reason,
        )
        if order.is_void:
            # Nothing to ask for, and the message is more use than a filed
            # request nobody can act on.
            return Response(
                {"detail": "This order has already been voided."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if (blocked := needs_primary_approval(request, guarded)) is not None:
            return blocked

        void_order(order, voided_by=request.user, reason=reason)
        record_done(request, guarded)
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
    # POST is only for the undo-delivery action; there is no create route here.
    http_method_names = ["get", "post", "patch", "head", "options"]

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

        # Delivered is a one-way door on this endpoint. Taking it back is a
        # correction to the department's record of what happened, so it goes
        # through undo-delivery, where the Primary Controller decides. Without
        # this, the ordinary status dropdown would be a way around that.
        fulfilment = self.get_object()

        # A collection and a delivery are different jobs with different steps.
        # Sending "out for delivery" on produce the customer is collecting, or
        # "ready to collect" on something being delivered, would leave the
        # customer reading a status that describes the wrong journey.
        requested_status = request.data.get("delivery_status")
        if requested_status:
            allowed = (
                COLLECTION_STATUSES if fulfilment.is_collection else DELIVERY_STATUSES
            )
            if requested_status not in allowed:
                return Response(
                    {
                        "detail": (
                            "That step does not apply to this order. Produce the "
                            "customer collects is marked ready and then handed "
                            "over; a delivery is started and then delivered."
                        )
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )
        moving_away = request.data.get("delivery_status") not in (
            None,
            DeliveryStatus.DELIVERED,
        )
        if fulfilment.delivery_status == DeliveryStatus.DELIVERED and moving_away:
            return Response(
                {
                    "detail": (
                        "This is already marked delivered. To take that back, use "
                        "Undo delivery. The Primary Controller has to allow it."
                    )
                },
                status=status.HTTP_409_CONFLICT,
            )
        return super().update(request, *args, **kwargs)

    @action(detail=True, methods=["post"], url_path="undo-delivery")
    def undo_delivery(self, request, pk=None):
        """Put a delivery back to pending because it never actually happened.

        Controllers only, and only the Primary Controller can complete it: a
        delivery that is undone changes what a farmer is owed, so one person is
        answerable for it.
        """
        if not request.user.is_controller:
            return Response(
                {
                    "detail": (
                        "Only the office can undo a delivery. Please tell them "
                        "what happened."
                    )
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        fulfilment = self.get_object()
        serializer = UndoDeliverySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        reason = serializer.validated_data["reason"]

        seller = fulfilment.seller
        guarded = GuardedAction(
            action=ApprovalAction.ORDER_UNDO_DELIVERY,
            target_id=fulfilment.pk,
            target_label=f"Order #{fulfilment.order_id}, {seller.name or seller.phone}",
            summary=(
                f"Undo the delivery on order #{fulfilment.order_id} by "
                f"{seller.name or seller.phone}. It goes back to pending."
            ),
            reason=reason,
        )
        if fulfilment.delivery_status != DeliveryStatus.DELIVERED:
            return Response(
                {"detail": "This delivery is not marked delivered."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if (blocked := needs_primary_approval(request, guarded)) is not None:
            return blocked

        undo_delivery_service(fulfilment, undone_by=request.user, reason=reason)
        record_done(request, guarded)
        return Response(SellerFulfilmentSerializer(fulfilment).data)
