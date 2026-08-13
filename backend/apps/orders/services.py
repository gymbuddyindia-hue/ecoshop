"""Checkout service (blueprint §6).

Turns a cart into an Order, splitting it into one Fulfilment per seller because
each seller delivers their own items. Runs in a single transaction: stock is
decremented under a row lock so two simultaneous checkouts cannot oversell, and
the unit price is snapshotted onto each OrderItem so later price or pull changes
never rewrite a placed order.
"""

from __future__ import annotations

from collections import defaultdict
from decimal import ROUND_HALF_UP, Decimal

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.listings.models import Listing, ListingStatus
from apps.notifications.services import (
    safe_notify_order_placed,
    safe_notify_order_released,
)

from .models import (
    DeliveryStatus,
    Fulfilment,
    Order,
    OrderItem,
    PaymentStatus,
    ServiceableArea,
)

_MONEY = Decimal("0.01")


def _money(value: Decimal) -> Decimal:
    return Decimal(value).quantize(_MONEY, rounding=ROUND_HALF_UP)


@transaction.atomic
def create_order(*, customer, address, payment_mode, items):
    """Create an order from cart items.

    items: list of {"listing": <int id>, "qty": <Decimal>}. Duplicate listing ids
    are merged. Raises ValidationError on any empty cart, unavailable listing, or
    insufficient stock — and rolls the whole thing back.
    """
    if not items:
        raise ValidationError("Your cart is empty.")

    # Only deliver to serviceable pincodes (§Phase 7).
    if not ServiceableArea.objects.filter(pincode=address.pincode, is_active=True).exists():
        raise ValidationError(
            f"We do not deliver to pincode {address.pincode} yet. "
            "Please choose a serviceable delivery address."
        )

    # Merge duplicate lines so stock is checked against the cumulative quantity.
    wanted: dict[int, Decimal] = defaultdict(lambda: Decimal("0"))
    for entry in items:
        wanted[int(entry["listing"])] += Decimal(entry["qty"])

    # Lock the listings for the duration of the transaction.
    listings = {
        listing.id: listing
        for listing in Listing.objects.select_for_update().filter(id__in=wanted.keys())
    }

    order = Order.objects.create(
        customer=customer,
        address=address,
        payment_mode=payment_mode,
        payment_status=PaymentStatus.PENDING,
        total=Decimal("0.00"),
    )

    fulfilments: dict[int, Fulfilment] = {}
    total = Decimal("0.00")

    # Deterministic order keeps results stable and tests predictable.
    for listing_id in sorted(wanted):
        qty = wanted[listing_id]
        listing = listings.get(listing_id)
        if listing is None:
            raise ValidationError(f"Listing {listing_id} does not exist.")
        if listing.status != ListingStatus.LIVE:
            raise ValidationError(f"'{listing.catalogue_item.name_en}' is no longer available.")
        if qty <= 0:
            raise ValidationError("Quantity must be greater than zero.")
        if qty > listing.stock_qty:
            raise ValidationError(
                f"Only {listing.stock_qty} {listing.unit.name} of "
                f"'{listing.catalogue_item.name_en}' left."
            )

        price = listing.approved_price
        line_total = _money(price * qty)

        fulfilment = fulfilments.get(listing.seller_id)
        if fulfilment is None:
            fulfilment = Fulfilment.objects.create(order=order, seller_id=listing.seller_id)
            fulfilments[listing.seller_id] = fulfilment

        OrderItem.objects.create(
            fulfilment=fulfilment,
            listing=listing,
            qty=qty,
            unit_price_at_purchase=price,
            line_total=line_total,
        )

        listing.stock_qty -= qty
        if listing.stock_qty <= 0:
            listing.status = ListingStatus.OUT_OF_STOCK
        listing.save(update_fields=["stock_qty", "status", "updated_at"])

        total += line_total

    order.total = _money(total)
    order.save(update_fields=["total"])

    # Tell the office and the sellers, but only once the sale is actually
    # committed: on_commit never runs for an order that rolls back, so nobody is
    # told about a purchase that did not happen. Deliberately the last thing we
    # do, and it swallows its own errors, so a notification problem can never
    # undo a completed checkout.
    transaction.on_commit(lambda: safe_notify_order_placed(order))
    return order


@transaction.atomic
def release_order_to_sellers(order: Order, *, approved_by) -> int:
    """Approve an order and let its sellers see it (§3, office oversight).

    Every fulfilment starts at awaiting_approval, which is invisible to the
    farmer it belongs to. A controller checking the order and releasing it is
    what turns it into work: only then does the farmer learn they have a sale,
    and only then can they start a delivery.

    Returns the number of fulfilments released. Approving an already-approved
    order releases nothing and leaves the original approver on the record, so a
    second click cannot rewrite who vetted it.
    """
    released = order.fulfilments.filter(
        delivery_status=DeliveryStatus.AWAITING_APPROVAL
    ).update(delivery_status=DeliveryStatus.PENDING)

    if released and order.approved_at is None:
        order.approved_at = timezone.now()
        order.approved_by = approved_by
        order.save(update_fields=["approved_at", "approved_by"])

    if released:
        # Same reasoning as checkout: tell people only once the release is
        # committed, and never let a failed message undo the approval.
        transaction.on_commit(lambda: safe_notify_order_released(order))

    return released
