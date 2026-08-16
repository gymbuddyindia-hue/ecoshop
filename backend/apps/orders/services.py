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

from .distance import distance_between_areas
from .models import (
    PICKUP_METHODS,
    DeliveryDistanceBand,
    DeliveryMethod,
    DeliveryStatus,
    Fulfilment,
    FulfilmentMethod,
    Order,
    OrderItem,
    PaymentStatus,
    ServiceableArea,
)

_MONEY = Decimal("0.01")

# Payment states that mean the department is holding the customer's money. If
# such an order is written off, that money has to go back, so the order is
# marked refunded rather than left reading as paid.
MONEY_TAKEN_STATUSES = frozenset(
    {
        PaymentStatus.CAPTURED,
        PaymentStatus.AWAITING_DEPOSIT,
        PaymentStatus.RECONCILED,
    }
)


def _money(value: Decimal) -> Decimal:
    return Decimal(value).quantize(_MONEY, rounding=ROUND_HALF_UP)


def price_seller_delivery(
    *, seller, seller_total: Decimal, destination, method=None, is_department=False
):
    """What one slice of an order costs to hand over, and how far it travels.

    Three routes, and which applies depends on who is selling and how:

    - **A collection costs nothing.** The customer is the one travelling, so
      there is nothing to charge for and no pincode to be serviceable.
    - **The department's own stock is priced by the customer's pincode.** The
      office does not move, so where the customer lives is the whole story.
      Never by distance, even if somebody puts a pickup pincode on an office
      account: that would silently start charging office stock by a rule meant
      for farmers.
    - **A farmer's produce delivered home is priced by distance**, when their
      pickup pincode and the destination both have coordinates and a band
      covers the gap. This is the point of distance pricing: a farmer 2 km away
      and one 30 km away are two different journeys. With no coordinates to go
      on it falls back to the destination pincode's terms, so nothing breaks
      while addresses are still being collected.

    Each seller's minimum spend is judged against their own produce total, not
    the order's. Reaching free delivery on a big order from one farmer should
    not also carry a small side order from a farmer twice as far away.

    This is the single place the rule lives, because two callers need it and
    they must never disagree: checkout, which charges it, and the quote the
    customer is shown before they commit. A quote that came out different from
    the bill is worse than no quote.

    Returns (charge, distance_km); distance is None when it did not apply.
    """
    if method is not None and method in PICKUP_METHODS:
        return Decimal("0.00"), None

    charge = Decimal("0.00")
    km = None

    origin = None
    if not is_department:
        pickup = (getattr(seller, "pickup_pincode", "") or "").strip()
        if pickup:
            origin = ServiceableArea.objects.filter(pincode=pickup).first()

    if origin is not None and destination is not None:
        km = distance_between_areas(origin, destination)

    band = DeliveryDistanceBand.for_distance(km) if km is not None else None
    if band is not None:
        charge = band.charge_for(seller_total)
    elif destination is not None:
        # No distance to go on, so price it the way this system always has.
        charge = destination.charge_for(seller_total)
        km = None

    return _money(charge), km


def _price_fulfilment_deliveries(fulfilments, *, area) -> Decimal:
    """Work out and store what each slice costs to hand over. Returns the sum."""
    total = Decimal("0.00")

    for fulfilment in fulfilments:
        items = list(fulfilment.items.all())
        seller_total = _money(
            sum((item.line_total for item in items), start=Decimal("0.00"))
        )
        # Department stock is priced by pincode, never by distance. Taken from
        # the listing rather than the account, because that is where the fact
        # lives and it cannot drift.
        is_department = any(item.listing.is_department for item in items)

        charge, km = price_seller_delivery(
            seller=fulfilment.seller,
            seller_total=seller_total,
            destination=area,
            method=fulfilment.method,
            is_department=is_department,
        )

        fulfilment.items_total = seller_total
        fulfilment.delivery_charge = charge
        fulfilment.distance_km = km
        fulfilment.save(
            update_fields=["items_total", "delivery_charge", "distance_km"]
        )
        total += fulfilment.delivery_charge

    return _money(total)


def resolve_delivery_method(
    listing, requested: str | None, order_preference: str | None = None
) -> str:
    """The method to use for one cart line, checked against what is allowed.

    The customer's phone proposes; the listing decides. A cart can sit for days
    while a controller changes what is possible, so what was offered when the
    item went in is never trusted at checkout.

    `order_preference` is the old whole-order "delivery or pickup" field. An app
    build still sending only that, with no per-item choice, meant collection for
    the whole order, so it is honoured where the listing allows a collection.
    An explicit per-item choice always wins over it.
    """
    allowed = listing.delivery_options
    name = listing.catalogue_item.name_en

    if not allowed:
        raise ValidationError(
            f"'{name}' has no collection or delivery arranged yet, so it cannot "
            "be bought. Please tell the office."
        )

    if requested is not None:
        if requested not in allowed:
            raise ValidationError(
                f"'{name}' cannot be received that way. Please choose again."
            )
        return requested

    # Nothing said for this line. An older client asking for a pickup order gets
    # a pickup where one is possible, rather than being silently charged for a
    # delivery it never asked for.
    if order_preference == FulfilmentMethod.PICKUP:
        for option in (DeliveryMethod.PICKUP_OFFICE, DeliveryMethod.PICKUP_FARMER):
            if option in allowed:
                return option

    # One option means there is nothing to choose and we can get on with it.
    if len(allowed) == 1:
        return allowed[0]
    raise ValidationError(f"Please choose how you want to receive '{name}'.")


def quote_order(*, customer, address, items, fulfilment_method=FulfilmentMethod.DELIVERY):
    """What this cart would cost, delivery included, before anyone commits.

    Checkout used to be the first place the delivery charge appeared. The app
    could work out the department's own pincode terms in the browser, but not a
    farmer's, because only the server knows where that farmer collects from. So
    for any cart holding a farmer's produce it said "shown on your order" and
    printed a total that left the charge out. The customer read one number and
    the deliverer asked for another. On a cash delivery, in a village, after a
    farmer has already made the trip, that is how a delivery gets refused.

    So the server answers the question instead. Same prices, same rule, same
    code as the real thing (price_seller_delivery), which is what makes the
    quote trustworthy rather than a second opinion.

    Reads only. Stock is deliberately not checked here: a quote is a question
    about money, and checkout remains the one place that decides whether the
    produce is really there.
    """
    if not items:
        raise ValidationError("Your cart is empty.")

    wanted: dict[int, Decimal] = defaultdict(lambda: Decimal("0"))
    asked_method: dict[int, str | None] = {}
    for entry in items:
        listing_id = int(entry["listing"])
        wanted[listing_id] += Decimal(entry["qty"])
        asked_method.setdefault(listing_id, entry.get("method"))

    listings = {
        listing.id: listing
        for listing in Listing.objects.select_related(
            "seller", "catalogue_item"
        ).filter(id__in=wanted.keys())
    }

    # Grouped by seller AND method, exactly as checkout will group it, so the
    # figure quoted is the figure charged.
    slices: dict[tuple[int, str], dict] = {}
    items_total = Decimal("0.00")
    wants_delivery = False

    for listing_id in sorted(wanted):
        listing = listings.get(listing_id)
        if listing is None or listing.status != ListingStatus.LIVE:
            # Quietly skipped rather than refused. A stale cart line should not
            # stop the customer seeing what the rest of it costs; checkout will
            # say so plainly when they try to buy it.
            continue
        options = listing.delivery_options
        if not options:
            continue
        requested = asked_method.get(listing_id)
        if requested in options:
            method = requested
        elif fulfilment_method == FulfilmentMethod.PICKUP and (
            set(options) & set(PICKUP_METHODS)
        ):
            method = next(m for m in options if m in PICKUP_METHODS)
        else:
            method = options[0]
        if method == DeliveryMethod.HOME_DELIVERY:
            wants_delivery = True

        line_total = _money(listing.approved_price * wanted[listing_id])
        entry = slices.setdefault(
            (listing.seller_id, method),
            {
                "seller": listing.seller,
                "method": method,
                "items_total": Decimal("0.00"),
                "is_department": False,
            },
        )
        entry["items_total"] += line_total
        entry["is_department"] = entry["is_department"] or listing.is_department
        items_total += line_total

    # Only needed if something is actually being delivered.
    area = None
    if wants_delivery:
        area = ServiceableArea.objects.filter(
            pincode=address.pincode, is_active=True
        ).first()
        if area is None:
            raise ValidationError(
                f"We do not deliver to pincode {address.pincode} yet. Choose "
                "another address, or collect those items instead."
            )

    delivery_total = Decimal("0.00")
    sellers = []
    for entry in slices.values():
        seller_total = _money(entry["items_total"])
        charge, km = price_seller_delivery(
            seller=entry["seller"],
            seller_total=seller_total,
            destination=area,
            method=entry["method"],
            is_department=entry["is_department"],
        )
        delivery_total += charge
        sellers.append(
            {
                "seller_name": entry["seller"].name or entry["seller"].phone,
                "method": entry["method"],
                "items_total": seller_total,
                "delivery_charge": charge,
                "distance_km": km,
            }
        )

    items_total = _money(items_total)
    delivery_total = _money(delivery_total)
    return {
        "items_total": items_total,
        "delivery_charge": delivery_total,
        "total": _money(items_total + delivery_total),
        "sellers": sellers,
    }


@transaction.atomic
def create_order(
    *, customer, address, payment_mode, items, fulfilment_method=FulfilmentMethod.DELIVERY
):
    """Create an order from cart items.

    items: list of {"listing": <int id>, "qty": <Decimal>, "method": <str>}.
    Duplicate listing ids are merged. Raises ValidationError on any empty cart,
    unavailable listing, disallowed method, or insufficient stock, and rolls the
    whole thing back.

    Each line carries how the customer wants that item handed over, chosen from
    what the controller allowed on that listing. Lines are then grouped into one
    fulfilment per seller AND method, because a farmer selling one thing for
    collection at the farm and another for delivery is making two journeys.

    Only home delivery needs a serviceable pincode, and only home delivery is
    charged for. A collection needs neither: the customer is the one travelling.
    """
    if not items:
        raise ValidationError("Your cart is empty.")

    # Merge duplicate lines so stock is checked against the cumulative quantity.
    # The method rides along on the line, so the same listing asked for twice
    # in two different ways is two entries, not one.
    wanted: dict[int, Decimal] = defaultdict(lambda: Decimal("0"))
    asked_method: dict[int, str | None] = {}
    for entry in items:
        listing_id = int(entry["listing"])
        wanted[listing_id] += Decimal(entry["qty"])
        asked_method.setdefault(listing_id, entry.get("method"))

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
        fulfilment_method=fulfilment_method,
        total=Decimal("0.00"),
        # Recorded now rather than read from the account later, so flagging or
        # unflagging a test account never rewrites what past orders were.
        is_test=customer.is_test_account,
    )

    fulfilments: dict[tuple[int, str], Fulfilment] = {}
    total = Decimal("0.00")
    # Set as soon as one line asks to be delivered; only then does the pincode
    # have to be serviceable.
    wants_delivery = False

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
        if listing.seller_id == customer.id:
            # A farmer buying their own produce would pay the department and
            # then be paid 90% of it back, leaving the payout sheet showing a
            # sale that never moved anything. The shop hides their own listings,
            # so reaching here means a stale cart or a hand-made request.
            raise ValidationError(
                f"'{listing.catalogue_item.name_en}' is your own produce. "
                "You cannot buy what you are selling."
            )
        if qty > listing.stock_qty:
            raise ValidationError(
                f"Only {listing.stock_qty} {listing.unit.name} of "
                f"'{listing.catalogue_item.name_en}' left."
            )

        method = resolve_delivery_method(
            listing, asked_method.get(listing_id), fulfilment_method
        )
        if method == DeliveryMethod.HOME_DELIVERY:
            wants_delivery = True

        price = listing.approved_price
        line_total = _money(price * qty)

        # One slice per seller AND method: two ways of handing over the same
        # farmer's produce are two journeys, priced and completed separately.
        key = (listing.seller_id, method)
        fulfilment = fulfilments.get(key)
        if fulfilment is None:
            fulfilment = Fulfilment.objects.create(
                order=order, seller_id=listing.seller_id, method=method
            )
            fulfilments[key] = fulfilment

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

    # A serviceable pincode is required only if something is actually being
    # delivered. An order collected entirely from the farm and the office can
    # go to an address anywhere.
    area = None
    if wants_delivery:
        area = ServiceableArea.objects.filter(
            pincode=address.pincode, is_active=True
        ).first()
        if area is None:
            raise ValidationError(
                f"We do not deliver to pincode {address.pincode} yet. Choose "
                "another address, or collect those items instead."
            )

    # Delivery is priced per slice, then added up. Each journey is charged for
    # itself, so one flat charge for the whole order would either overcharge the
    # near farmer or undercharge the far one. Computed here from saved records
    # rather than taken from the client: what a customer is charged is never
    # something their phone gets to decide.
    items_total = _money(total)
    delivery_total = _price_fulfilment_deliveries(fulfilments.values(), area=area)

    order.items_total = items_total
    order.delivery_charge = _money(delivery_total)
    order.total = _money(items_total + delivery_total)
    order.save(update_fields=["items_total", "delivery_charge", "total"])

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
    if order.is_void:
        raise ValidationError(
            "This order has been voided. It cannot be sent to the sellers."
        )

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


@transaction.atomic
def void_order(order: Order, *, voided_by, reason: str) -> Order:
    """Write an order off as never having been a real sale.

    A prank, a mistake, or a scam. The order row is kept: deleting it would
    leave a gap in the numbering that nobody could account for later, and the
    department has to be able to show what was cancelled and by whom. Instead it
    is marked void, which takes it out of every money report and out of the
    farmers' payout sheet.

    The stock goes back, because nothing was really sold. Only stock from
    fulfilments that have not been delivered: if a farmer has already handed
    produce over, that produce is gone whatever the office decides about the
    money, and silently adding it back would leave them selling stock they no
    longer have.

    An order whose money is already confirmed can still be written off, because
    a delivery is sometimes recorded that never happened and the department has
    to be able to correct it. The ledger rows are not touched: it is append-only
    and tamper-evident by design. They stop counting instead, since every report
    and the payout sheet skip voided orders, and the payment is marked refunded,
    which is what the office then owes the customer in cash.

    This is not a routine step. It is guarded so that only the Primary
    Controller can allow it (see apps.approvals).
    """
    if order.is_void:
        raise ValidationError("This order has already been voided.")

    reason = (reason or "").strip()
    if not reason:
        raise ValidationError("Please give a reason for voiding this order.")

    for fulfilment in order.fulfilments.prefetch_related("items__listing"):
        already_delivered = fulfilment.delivery_status == DeliveryStatus.DELIVERED
        for item in fulfilment.items.all():
            if already_delivered:
                continue
            listing = Listing.objects.select_for_update().get(pk=item.listing_id)
            listing.stock_qty += item.qty
            # It came off sale by selling out; with stock back it can sell again.
            if listing.status == ListingStatus.OUT_OF_STOCK and listing.stock_qty > 0:
                listing.status = ListingStatus.LIVE
            listing.save(update_fields=["stock_qty", "status", "updated_at"])

    order.fulfilments.exclude(delivery_status=DeliveryStatus.DELIVERED).update(
        delivery_status=DeliveryStatus.CANCELLED
    )

    order.is_void = True
    order.void_reason = reason
    order.voided_at = timezone.now()
    order.voided_by = voided_by

    fields = ["is_void", "void_reason", "voided_at", "voided_by"]
    if order.payment_status in MONEY_TAKEN_STATUSES:
        # Money that reached the department on an order that turned out not to
        # be a sale is money owed back. Saying so on the order is how the office
        # knows to hand it over; nothing here moves it on its own.
        order.payment_status = PaymentStatus.REFUNDED
        fields.append("payment_status")

    order.save(update_fields=fields)
    return order


@transaction.atomic
def cancel_own_order(order: Order, *, customer) -> Order:
    """A customer changing their mind before anyone has been told.

    Safe precisely because it is early. Until the office approves an order, no
    farmer knows it exists and nothing has been picked or packed, so calling it
    off costs nobody anything and the produce goes straight back on sale.

    That window is the whole point. Without it every mis-tap became a phone
    call to the office and then a write-off, which now needs the Primary
    Controller: a lot of ceremony for someone who pressed the wrong button and
    noticed immediately. Once the order is approved this refuses, and the
    customer rings the office as before.

    Marked void with the customer named as the reason, so it stays out of the
    money reports and the record still says who called it off and when.
    """
    if order.customer_id != customer.id:
        raise ValidationError("That is not your order.")
    if order.is_void:
        raise ValidationError("This order has already been cancelled.")

    released = order.fulfilments.exclude(
        delivery_status=DeliveryStatus.AWAITING_APPROVAL
    ).exists()
    if released:
        raise ValidationError(
            "The office has already sent this order to the seller, so it cannot "
            "be cancelled here. Please ring the office."
        )

    for fulfilment in order.fulfilments.prefetch_related("items__listing"):
        for item in fulfilment.items.all():
            listing = Listing.objects.select_for_update().get(pk=item.listing_id)
            listing.stock_qty += item.qty
            if listing.status == ListingStatus.OUT_OF_STOCK and listing.stock_qty > 0:
                listing.status = ListingStatus.LIVE
            listing.save(update_fields=["stock_qty", "status", "updated_at"])

    order.fulfilments.update(delivery_status=DeliveryStatus.CANCELLED)

    order.is_void = True
    order.void_reason = "Cancelled by the customer before the office approved it."
    order.voided_at = timezone.now()
    order.voided_by = customer
    order.save(update_fields=["is_void", "void_reason", "voided_at", "voided_by"])
    return order


@transaction.atomic
def undo_delivery(fulfilment: Fulfilment, *, undone_by, reason: str) -> Fulfilment:
    """Put a delivery back to pending because it never actually happened.

    Marked delivered by mistake, or marked delivered on a phone call that turned
    out to be about a different order. The fulfilment goes back to pending, so
    it is on the seller's list again as work still to do.

    Stock is deliberately left alone. It came off when the order was placed and
    is still spoken for by this order, which is once again live; adding it back
    would put the same produce on sale twice.

    Undoing a delivery is guarded so that only the Primary Controller can allow
    it (see apps.approvals).
    """
    if fulfilment.delivery_status != DeliveryStatus.DELIVERED:
        raise ValidationError("This delivery is not marked delivered.")
    if fulfilment.order.is_void:
        raise ValidationError(
            "This order has been written off. Its deliveries cannot be changed."
        )

    reason = (reason or "").strip()
    if not reason:
        raise ValidationError("Please say why this delivery is being undone.")

    fulfilment.delivery_status = DeliveryStatus.PENDING
    fulfilment.save(update_fields=["delivery_status"])
    return fulfilment
