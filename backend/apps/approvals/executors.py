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
}


def run(approval: ApprovalRequest, actor: User) -> str:
    """Carry out an allowed request. Returns a sentence describing what changed."""
    executor = EXECUTORS.get(approval.action)
    if executor is None:
        raise ValidationError("This kind of request can no longer be carried out.")
    return executor(approval, actor)
