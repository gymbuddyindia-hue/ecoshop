"""Orders domain: Address, Order, Fulfilment, OrderItem (blueprint §4, §6).

A cart can hold items from several sellers. On checkout the Order splits into one
Fulfilment per seller, because each seller delivers their own items. OrderItem
snapshots the unit price at purchase so later price/pull changes never rewrite
historic orders.
"""

from __future__ import annotations

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models

from apps.listings.models import Listing


class PaymentMode(models.TextChoices):
    PREPAID = "prepaid", "Prepaid (Razorpay)"
    COD_UPI = "cod_upi", "COD: UPI at delivery"
    COD_CASH = "cod_cash", "COD: cash at delivery"


class PaymentStatus(models.TextChoices):
    PENDING = "pending", "Pending"
    CAPTURED = "captured", "Captured / confirmed"
    AWAITING_DEPOSIT = "awaiting_deposit", "Cash awaiting deposit"
    RECONCILED = "reconciled", "Reconciled at department"
    FAILED = "failed", "Failed"
    REFUNDED = "refunded", "Refunded"


class DeliveryStatus(models.TextChoices):
    # Where every fulfilment starts. The office vets an order before the seller
    # is told it exists, so nothing reaches a farmer unchecked.
    AWAITING_APPROVAL = "awaiting_approval", "Waiting for office approval"
    PENDING = "pending", "Pending"
    ASSIGNED = "assigned", "Assigned"
    OUT_FOR_DELIVERY = "out_for_delivery", "Out for delivery"
    DELIVERED = "delivered", "Delivered"
    CANCELLED = "cancelled", "Cancelled"


class Address(models.Model):
    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="addresses"
    )
    label = models.CharField(max_length=50, blank=True)
    line = models.TextField()
    pincode = models.CharField(max_length=10)
    phone = models.CharField(max_length=20)
    # The one offered first at checkout. A customer keeps several addresses and
    # picks per order, so this is a starting point, never a restriction. At most
    # one per customer; kept true by AddressViewSet, which is the only writer.
    is_default = models.BooleanField(default=False)
    # Removed by the customer, but kept because an order was delivered here and
    # that record must survive. Hidden from their address book and from
    # checkout; still shown on the order it belongs to.
    is_archived = models.BooleanField(default=False)

    class Meta:
        # Default first, then newest, so the checkout dropdown opens on the
        # address the customer usually wants.
        ordering = ["-is_default", "-id"]

    def __str__(self) -> str:
        return f"{self.label or 'Address'} ({self.pincode})"


class Order(models.Model):
    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="orders"
    )
    address = models.ForeignKey(
        Address, on_delete=models.PROTECT, related_name="orders", null=True
    )
    payment_mode = models.CharField(max_length=20, choices=PaymentMode.choices)
    payment_status = models.CharField(
        max_length=20, choices=PaymentStatus.choices, default=PaymentStatus.PENDING
    )
    total = models.DecimalField(
        max_digits=12, decimal_places=2, validators=[MinValueValidator(0)]
    )
    created_at = models.DateTimeField(auto_now_add=True)

    # Who in the office released this order to its sellers, and when. Kept as a
    # record: a farmer being asked to deliver traces back to a named controller.
    approved_at = models.DateTimeField(null=True, blank=True)
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="approved_orders",
    )

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["customer"]),
            models.Index(fields=["payment_status"]),
        ]

    def __str__(self) -> str:
        return f"Order #{self.pk} by {self.customer}"


class Fulfilment(models.Model):
    """One slice of an order belonging to a single seller."""

    order = models.ForeignKey(
        Order, on_delete=models.CASCADE, related_name="fulfilments"
    )
    seller = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="fulfilments"
    )
    delivery_status = models.CharField(
        max_length=20,
        choices=DeliveryStatus.choices,
        default=DeliveryStatus.AWAITING_APPROVAL,
    )
    # Free-text in v1: department deliveries are assigned offline by the admin (§2).
    assigned_to = models.CharField(max_length=150, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["seller"]), models.Index(fields=["order"])]

    def __str__(self) -> str:
        return f"Fulfilment of order #{self.order_id} for {self.seller}"


class OrderItem(models.Model):
    fulfilment = models.ForeignKey(
        Fulfilment, on_delete=models.CASCADE, related_name="items"
    )
    listing = models.ForeignKey(
        Listing, on_delete=models.PROTECT, related_name="order_items"
    )
    qty = models.DecimalField(
        max_digits=10, decimal_places=2, validators=[MinValueValidator(0)]
    )
    unit_price_at_purchase = models.DecimalField(
        max_digits=10, decimal_places=2, validators=[MinValueValidator(0)]
    )
    line_total = models.DecimalField(
        max_digits=12, decimal_places=2, validators=[MinValueValidator(0)]
    )

    def __str__(self) -> str:
        return f"{self.qty} x {self.listing} @ {self.unit_price_at_purchase}"


class ServiceableArea(models.Model):
    """A pincode the department delivers to (blueprint §Phase 7 / §4 pincode limit).

    Checkout is refused for any address whose pincode is not an active serviceable
    area. Controllers manage this list from the dashboard.
    """

    pincode = models.CharField(max_length=10, unique=True)
    place_name = models.CharField(max_length=120, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["pincode"]

    def __str__(self) -> str:
        return f"{self.pincode} {self.place_name}".strip()


class DepartmentUpi(models.Model):
    """The department's UPI details, shown as a QR at delivery for COD-UPI.

    All customer money goes to the department first (the farmer's share is paid
    out afterwards per the ledger), so the QR at the door is ALWAYS the
    department's UPI — never a farmer's or deliverer's personal one. Single row
    (pk=1), managed by controllers from the dashboard.
    """

    SINGLETON_PK = 1

    vpa = models.CharField("UPI ID (VPA)", max_length=100, blank=True)
    payee_name = models.CharField(max_length=100, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Department UPI"
        verbose_name_plural = "Department UPI"

    def save(self, *args, **kwargs):
        self.pk = self.SINGLETON_PK  # enforce the single row
        super().save(*args, **kwargs)

    @classmethod
    def load(cls) -> "DepartmentUpi":
        obj, _ = cls.objects.get_or_create(pk=cls.SINGLETON_PK)
        return obj

    def __str__(self) -> str:
        return self.vpa or "(UPI not set)"
