"""What actually happens when the Primary Controller allows a request.

One function per action. Each takes the stored request and the controller who
allowed it, and does exactly what the requester would have done had they been
allowed to do it themselves. They are called only from the approve endpoint.

Every executor raises rest_framework's ValidationError when it cannot go ahead:
the order was written off in the meantime, the pincode is already gone, the
delivery was corrected by hand. The caller turns that into the request's
apply_error so the office can see what stopped it.
"""

from __future__ import annotations

from decimal import Decimal, InvalidOperation

from rest_framework.exceptions import ValidationError

from apps.accounts.models import Role, User
from apps.accounts.services import deactivate_farmer
from apps.orders.models import DeliveryDistanceBand, Fulfilment, Order, ServiceableArea
from apps.orders.services import undo_delivery, void_order

from .models import ApprovalAction, ApprovalRequest

# Only these may be set from a stored payload. A request is data that sat in the
# database between being made and being allowed, so it is never trusted to name
# its own columns.
#
# The charges are what needs allowing; the coordinates ride along because the
# dashboard saves a pincode's delivery terms in one form, and dropping them
# would silently undo half of what the requester filled in.
AREA_FIELDS = ("minimum_order_value", "delivery_charge", "latitude", "longitude")
BAND_FIELDS = (
    "from_km",
    "to_km",
    "minimum_order_value",
    "delivery_charge",
    "is_active",
)
# Fields where blank is a real answer: an open-ended last band, and a pincode
# whose location has not been looked up (or is being cleared).
NULLABLE_FIELDS = frozenset({"to_km", "latitude", "longitude"})
# Coordinates are the only ones that may legitimately be below zero.
SIGNED_FIELDS = frozenset({"latitude", "longitude"})


def _decimal(value, field: str) -> Decimal | None:
    if value is None or value == "":
        return None
    try:
        return Decimal(str(value))
    except (InvalidOperation, TypeError) as exc:
        raise ValidationError(f"'{field}' is not a number.") from exc


def _get(model, pk, missing: str):
    obj = model.objects.filter(pk=pk).first()
    if obj is None:
        raise ValidationError(missing)
    return obj


def _apply_fields(obj, payload: dict, allowed: tuple[str, ...]) -> list[str]:
    """Copy the allowed keys of payload onto obj. Returns the fields changed."""
    changed: list[str] = []
    for name in allowed:
        if name not in payload:
            continue
        value = payload[name]
        if name == "is_active":
            setattr(obj, name, bool(value))
        else:
            parsed = _decimal(value, name)
            if parsed is None and name not in NULLABLE_FIELDS:
                raise ValidationError(f"'{name}' cannot be empty.")
            if parsed is not None and parsed < 0 and name not in SIGNED_FIELDS:
                raise ValidationError(f"'{name}' cannot be negative.")
            setattr(obj, name, parsed)
        changed.append(name)
    return changed


# --- Orders ---------------------------------------------------------------


def _void_order(approval: ApprovalRequest, actor: User) -> str:
    order = _get(Order, approval.target_id, "This order no longer exists.")
    void_order(order, voided_by=actor, reason=approval.reason)
    return f"Order #{order.pk} written off."


def _undo_delivery(approval: ApprovalRequest, actor: User) -> str:
    fulfilment = _get(
        Fulfilment, approval.target_id, "This delivery no longer exists."
    )
    undo_delivery(fulfilment, undone_by=actor, reason=approval.reason)
    return f"Delivery on order #{fulfilment.order_id} is pending again."


# --- People ---------------------------------------------------------------


def _deactivate_farmer(approval: ApprovalRequest, actor: User) -> str:
    farmer = _get(User, approval.target_id, "This farmer no longer exists.")
    if farmer.role != Role.FARMER:
        raise ValidationError("This account is not a farmer.")
    pulled = deactivate_farmer(farmer)
    return (
        f"{farmer.name or farmer.phone} can no longer sign in. "
        f"{pulled} listing{'' if pulled == 1 else 's'} taken off sale."
    )


# --- Delivery pincodes ----------------------------------------------------


def _delete_area(approval: ApprovalRequest, actor: User) -> str:
    area = _get(ServiceableArea, approval.target_id, "This pincode is already gone.")
    label = str(area)
    area.delete()
    return f"Pincode {label} removed. Nobody can order to it now."


def _update_area_charges(approval: ApprovalRequest, actor: User) -> str:
    area = _get(ServiceableArea, approval.target_id, "This pincode no longer exists.")
    changed = _apply_fields(area, approval.payload, AREA_FIELDS)
    if not changed:
        raise ValidationError("This request carries no charges to change.")
    area.save(update_fields=changed)
    return f"Charges updated for pincode {area.pincode}."


# --- Distance charges -----------------------------------------------------


def _create_band(approval: ApprovalRequest, actor: User) -> str:
    band = DeliveryDistanceBand()
    if not _apply_fields(band, approval.payload, BAND_FIELDS):
        raise ValidationError("This request carries no distance charge to add.")
    if band.from_km is None:
        raise ValidationError("A distance charge needs a starting distance.")
    band.save()
    return f"Distance charge {band} added."


def _update_band(approval: ApprovalRequest, actor: User) -> str:
    band = _get(
        DeliveryDistanceBand, approval.target_id, "This distance charge no longer exists."
    )
    changed = _apply_fields(band, approval.payload, BAND_FIELDS)
    if not changed:
        raise ValidationError("This request carries nothing to change.")
    band.save(update_fields=changed)
    return f"Distance charge {band} updated."


def _delete_band(approval: ApprovalRequest, actor: User) -> str:
    band = _get(
        DeliveryDistanceBand, approval.target_id, "This distance charge is already gone."
    )
    label = str(band)
    band.delete()
    return f"Distance charge {label} removed."


def _cancel_payout(approval: ApprovalRequest, actor: User) -> str:
    from apps.ledger.models import Payout
    from apps.ledger.services import cancel_payout

    payout = _get(Payout, approval.target_id, "This payment record no longer exists.")
    cancel_payout(payout, cancelled_by=actor, reason=approval.reason)
    who = payout.seller.name or payout.seller.phone
    return f"Payment of Rs {payout.amount} to {who} struck out. They are owed it again."


# --- Listings -------------------------------------------------------------

# What a farmer or controller may correct on their own account, and what an
# office edit may set on a farmer's. The phone is here on purpose: it is the
# farmer's login, so changing it is a real thing the office sometimes has to do,
# and it is guarded rather than forbidden.
FARMER_FIELDS = ("name", "phone", "pickup_address", "pickup_pincode")
CATALOGUE_FIELDS = ("name_en", "name_ml", "section", "default_unit", "is_active")


def _delete_listing(approval: ApprovalRequest, actor: User) -> str:
    from apps.listings.models import Listing

    listing = _get(Listing, approval.target_id, "This listing is already gone.")
    label = f"{listing.catalogue_item.name_en} from {listing.seller.name or listing.seller.phone}"
    if listing.order_items.exists():
        raise ValidationError(
            "This listing has been sold, so it is part of a real order and "
            "cannot be deleted. Pull it from sale instead."
        )
    listing.delete()
    return f"Listing removed: {label}."


def _update_catalogue(approval: ApprovalRequest, actor: User) -> str:
    from apps.catalogue.models import CatalogueItem, Section, Unit

    item = _get(CatalogueItem, approval.target_id, "This item no longer exists.")
    payload = approval.payload
    for field in CATALOGUE_FIELDS:
        if field not in payload:
            continue
        value = payload[field]
        if field == "section":
            value = _get(Section, value, "That section no longer exists.")
        elif field == "default_unit":
            value = _get(Unit, value, "That unit no longer exists.")
        elif field == "is_active":
            value = bool(value)
        setattr(item, field, value)
    item.save()
    return f"Catalogue item updated: {item.name_en}."


def _delete_catalogue(approval: ApprovalRequest, actor: User) -> str:
    from apps.catalogue.models import CatalogueItem

    item = _get(CatalogueItem, approval.target_id, "This item is already gone.")
    name = item.name_en
    if item.listings.exists():
        # Deleting it would break every listing and every past order that named
        # it. Hidden instead, which stops it being listed again while leaving
        # the history readable.
        item.is_active = False
        item.save(update_fields=["is_active"])
        return (
            f"'{name}' has been sold before, so it is hidden rather than deleted. "
            "It can no longer be listed, and past orders still read correctly."
        )
    item.delete()
    return f"Catalogue item removed: {name}."


def _update_farmer(approval: ApprovalRequest, actor: User) -> str:
    from apps.accounts.sessions import revoke_all_sessions

    farmer = _get(User, approval.target_id, "This farmer no longer exists.")
    if farmer.role != Role.FARMER:
        raise ValidationError("This account is not a farmer.")

    payload = approval.payload
    changed = []
    phone_changed = False
    for field in FARMER_FIELDS:
        if field not in payload:
            continue
        value = payload[field]
        if field == "phone":
            value = str(value).strip()
            if value != farmer.phone:
                if User.objects.filter(phone=value).exclude(pk=farmer.pk).exists():
                    raise ValidationError("That mobile number is already registered.")
                phone_changed = True
        setattr(farmer, field, value)
        changed.append(field)

    if not changed:
        raise ValidationError("This request carries nothing to change.")
    farmer.save(update_fields=changed)

    who = farmer.name or farmer.phone
    if phone_changed:
        # Their login just changed. Leaving the old session alive would let them
        # keep working while believing the old number still signs them in, and
        # they would only find out at the worst moment.
        revoke_all_sessions(farmer)
        return (
            f"{who} updated. Their mobile number changed, so they have been "
            "signed out and must sign in with the new number."
        )
    return f"{who} updated."


EXECUTORS = {
    ApprovalAction.ORDER_VOID: _void_order,
    ApprovalAction.ORDER_UNDO_DELIVERY: _undo_delivery,
    ApprovalAction.FARMER_DEACTIVATE: _deactivate_farmer,
    ApprovalAction.AREA_DELETE: _delete_area,
    ApprovalAction.AREA_CHARGES: _update_area_charges,
    ApprovalAction.BAND_CREATE: _create_band,
    ApprovalAction.BAND_UPDATE: _update_band,
    ApprovalAction.BAND_DELETE: _delete_band,
    ApprovalAction.PAYOUT_CANCEL: _cancel_payout,
    ApprovalAction.LISTING_DELETE: _delete_listing,
    ApprovalAction.CATALOGUE_UPDATE: _update_catalogue,
    ApprovalAction.CATALOGUE_DELETE: _delete_catalogue,
    ApprovalAction.FARMER_UPDATE: _update_farmer,
}


def run(approval: ApprovalRequest, actor: User) -> str:
    """Carry out an allowed request. Returns a sentence describing what changed."""
    executor = EXECUTORS.get(approval.action)
    if executor is None:
        raise ValidationError("This kind of request can no longer be carried out.")
    return executor(approval, actor)
