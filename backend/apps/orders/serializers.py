"""Serializers for the orders domain (blueprint §4, §6)."""

from __future__ import annotations

from decimal import Decimal

from django.conf import settings
from rest_framework import serializers

from .models import (
    Address,
    DeliveryDistanceBand,
    DeliveryMethod,
    DeliveryStatus,
    DepartmentUpi,
    Fulfilment,
    FulfilmentMethod,
    Order,
    OrderItem,
    PaymentMode,
    ServiceableArea,
)


class DepartmentUpiSerializer(serializers.ModelSerializer):
    class Meta:
        model = DepartmentUpi
        fields = ["vpa", "payee_name", "updated_at"]
        read_only_fields = ["updated_at"]


class AddressSerializer(serializers.ModelSerializer):
    class Meta:
        model = Address
        fields = ["id", "label", "line", "pincode", "phone", "is_default"]
        # is_default is set through the set-default action (and automatically for
        # a customer's first address), never by writing the flag directly, so
        # that only one address can hold it.
        read_only_fields = ["id", "is_default"]


class ServiceableAreaSerializer(serializers.ModelSerializer):
    class Meta:
        model = ServiceableArea
        fields = [
            "id", "pincode", "place_name", "is_active",
            "minimum_order_value", "delivery_charge",
            # Used to work out how far a farmer is from this pincode.
            "latitude", "longitude",
            "created_at",
        ]
        read_only_fields = ["id", "created_at"]


class DeliveryDistanceBandSerializer(serializers.ModelSerializer):
    class Meta:
        model = DeliveryDistanceBand
        fields = [
            "id", "from_km", "to_km",
            "minimum_order_value", "delivery_charge", "is_active", "created_at",
        ]
        read_only_fields = ["id", "created_at"]

    def validate(self, attrs):
        lower = attrs.get("from_km", getattr(self.instance, "from_km", None))
        upper = attrs.get("to_km", getattr(self.instance, "to_km", None))
        if lower is not None and upper is not None and upper <= lower:
            raise serializers.ValidationError(
                {"to_km": "The upper distance must be greater than the lower one."}
            )
        return attrs


class OrderItemSerializer(serializers.ModelSerializer):
    item_name = serializers.CharField(source="listing.catalogue_item.name_en", read_only=True)
    unit_name = serializers.CharField(source="listing.unit.name", read_only=True)

    class Meta:
        model = OrderItem
        fields = [
            "id",
            "listing",
            "item_name",
            "unit_name",
            "qty",
            "unit_price_at_purchase",
            "line_total",
        ]
        read_only_fields = fields


class FulfilmentItemsMixin(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True, read_only=True)
    seller_name = serializers.CharField(source="seller.name", read_only=True)


class OrderFulfilmentSerializer(FulfilmentItemsMixin):
    """Fulfilment as seen inside the customer's own order."""

    method_display = serializers.CharField(source="get_method_display", read_only=True)
    collect_from = serializers.SerializerMethodField()

    def get_collect_from(self, obj: Fulfilment) -> dict | None:
        """Where to go and who to ring, for produce being collected.

        Only for a farm collection, and only once the office has approved the
        order. This is the one place Eco-Shop gives a customer a farmer's
        address, so it is withheld until there is a real, vetted order behind
        it: before approval the farmer has not even been told it exists.
        """
        if obj.method != DeliveryMethod.PICKUP_FARMER:
            return None
        if obj.delivery_status == DeliveryStatus.AWAITING_APPROVAL:
            return None
        seller = obj.seller
        return {
            "name": seller.name or seller.phone,
            "phone": seller.phone,
            "address": seller.pickup_address,
            "pincode": seller.pickup_pincode,
        }

    class Meta:
        model = Fulfilment
        fields = [
            "id", "seller", "seller_name", "delivery_status", "items",
            # How this part reaches the customer, and, for a farm collection,
            # where to go. Only filled in once the office has approved.
            "method", "method_display", "collect_from",
            # Delivery is priced per seller, so the customer can see which part
            # of the order carried which charge rather than one unexplained sum.
            "items_total", "delivery_charge", "distance_km",
        ]
        read_only_fields = fields


class OrderSerializer(serializers.ModelSerializer):
    """An order as seen by the customer who placed it, and by controllers
    monitoring every order from the dashboard.

    The customer's name and phone are here for the controller's order list: the
    office needs to know who to call about an order. Customers only ever receive
    their own orders from this endpoint, so it is their own details echoed back.
    """

    fulfilments = OrderFulfilmentSerializer(many=True, read_only=True)
    address_detail = AddressSerializer(source="address", read_only=True)
    customer_name = serializers.CharField(source="customer.name", read_only=True)
    customer_phone = serializers.CharField(source="customer.phone", read_only=True)
    voided_by_name = serializers.CharField(
        source="voided_by.name", read_only=True, default=None
    )
    approved_by_name = serializers.CharField(
        source="approved_by.name", read_only=True, default=None
    )
    needs_approval = serializers.SerializerMethodField()

    def get_needs_approval(self, obj: Order) -> bool:
        """Whether any part of this order is still hidden from its seller."""
        return any(
            f.delivery_status == DeliveryStatus.AWAITING_APPROVAL
            for f in obj.fulfilments.all()
        )

    class Meta:
        model = Order
        fields = [
            "id",
            "customer",
            "customer_name",
            "customer_phone",
            "address",
            "address_detail",
            "needs_approval",
            "approved_at",
            "approved_by",
            "approved_by_name",
            "payment_mode",
            "payment_status",
            "fulfilment_method",
            "items_total",
            "delivery_charge",
            "total",
            "is_test",
            "is_void",
            "void_reason",
            "voided_at",
            "voided_by_name",
            "created_at",
            "fulfilments",
        ]
        read_only_fields = fields


class CheckoutItemSerializer(serializers.Serializer):
    listing = serializers.IntegerField()
    qty = serializers.DecimalField(
        max_digits=10, decimal_places=2, min_value=Decimal("0.01")
    )
    # How the customer wants this particular item handed over. Optional on the
    # wire so an older app build still works: with one option there is nothing
    # to choose, and with several the server asks them to pick rather than
    # guessing. Always checked against the listing, never trusted on its own.
    method = serializers.ChoiceField(
        choices=DeliveryMethod.choices, required=False, allow_null=True
    )


class CheckoutSerializer(serializers.Serializer):
    """Cart checkout payload."""

    address = serializers.PrimaryKeyRelatedField(queryset=Address.objects.all())
    payment_mode = serializers.ChoiceField(choices=PaymentMode.choices)
    # Delivered unless the customer says they are collecting it themselves. The
    # delivery charge is worked out on the server from this and the pincode, so
    # nothing here decides what anyone is charged.
    fulfilment_method = serializers.ChoiceField(
        choices=FulfilmentMethod.choices, default=FulfilmentMethod.DELIVERY
    )
    items = CheckoutItemSerializer(many=True, allow_empty=False)

    def validate_address(self, address: Address) -> Address:
        if address.customer_id != self.context["request"].user.id:
            raise serializers.ValidationError("That address is not yours.")
        return address

    def validate_payment_mode(self, mode: str) -> str:
        # Prepaid stays rejected until the Razorpay integration is live
        # (settings.PREPAID_ENABLED). The app hides the option too; this is the
        # server-side guarantee.
        if mode == PaymentMode.PREPAID and not settings.PREPAID_ENABLED:
            raise serializers.ValidationError(
                "Online payment is not available yet. Please choose cash or UPI at delivery."
            )
        return mode


class SellerFulfilmentSerializer(FulfilmentItemsMixin):
    """Farmer / controller view of a fulfilment.

    Exposes only the minimal customer details needed to deliver (name, phone,
    address) — the deliberate minimal-disclosure design from §12.
    """

    customer_name = serializers.CharField(source="order.customer.name", read_only=True)
    customer_phone = serializers.CharField(source="order.customer.phone", read_only=True)
    delivery_address = AddressSerializer(source="order.address", read_only=True)
    payment_mode = serializers.CharField(source="order.payment_mode", read_only=True)
    payment_status = serializers.CharField(source="order.payment_status", read_only=True)
    method_display = serializers.CharField(source="get_method_display", read_only=True)
    is_collection = serializers.BooleanField(read_only=True)

    class Meta:
        model = Fulfilment
        fields = [
            "id",
            "order",
            "seller",
            "seller_name",
            "delivery_status",
            # A collection is a different job from a delivery: the seller keeps
            # it aside and says when it is ready, rather than travelling.
            "method",
            "method_display",
            "is_collection",
            "assigned_to",
            "customer_name",
            "customer_phone",
            "delivery_address",
            "payment_mode",
            "payment_status",
            "items",
            "created_at",
        ]
        read_only_fields = [
            f for f in fields if f not in {"delivery_status", "assigned_to"}
        ]


class VoidOrderSerializer(serializers.Serializer):
    """Writing an order off. The reason is required and kept on the record: the
    department has to be able to say why a sale was cancelled."""

    reason = serializers.CharField(max_length=255)

    def validate_reason(self, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError("Please give a reason for voiding this order.")
        return cleaned


class QuoteSerializer(serializers.Serializer):
    """Asking what a cart would cost, delivery included, before committing.

    Deliberately the same shape as checkout, so the thing quoted and the thing
    bought cannot drift apart.
    """

    address = serializers.PrimaryKeyRelatedField(queryset=Address.objects.all())
    fulfilment_method = serializers.ChoiceField(
        choices=FulfilmentMethod.choices, default=FulfilmentMethod.DELIVERY
    )
    items = CheckoutItemSerializer(many=True, allow_empty=False)

    def validate_address(self, address: Address) -> Address:
        if address.customer_id != self.context["request"].user.id:
            raise serializers.ValidationError("That address is not yours.")
        return address


class QuoteSellerSerializer(serializers.Serializer):
    """One slice of a quote: one seller, one way of handing it over."""

    seller_name = serializers.CharField()
    method = serializers.CharField()
    items_total = serializers.DecimalField(max_digits=12, decimal_places=2)
    delivery_charge = serializers.DecimalField(max_digits=10, decimal_places=2)
    distance_km = serializers.DecimalField(
        max_digits=6, decimal_places=2, allow_null=True
    )


class QuoteResultSerializer(serializers.Serializer):
    items_total = serializers.DecimalField(max_digits=12, decimal_places=2)
    delivery_charge = serializers.DecimalField(max_digits=10, decimal_places=2)
    total = serializers.DecimalField(max_digits=12, decimal_places=2)
    sellers = QuoteSellerSerializer(many=True)


class UndoDeliverySerializer(serializers.Serializer):
    """Taking a delivery back to pending. The reason is required: a farmer's
    payout changes, so the department has to be able to say why."""

    reason = serializers.CharField(max_length=255)

    def validate_reason(self, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError(
                "Please say why this delivery is being undone."
            )
        return cleaned
