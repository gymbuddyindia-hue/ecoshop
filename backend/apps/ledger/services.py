"""Commission computation (blueprint §7).

Department items are 100% department. Farmer items split by the CommissionRatio
that was effective at the time of the order — callers pass that ratio in, never
the current one.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

from django.db import transaction

from .models import GENESIS_HASH, CommissionRatio, LedgerEntry

_CENT = Decimal("0.01")


def compute_split(
    gross: Decimal, ratio: CommissionRatio, *, is_department: bool
) -> tuple[Decimal, Decimal]:
    """Return (department_share, farmer_share) summing exactly to gross.

    The farmer share is derived as the remainder so the two always reconcile to
    the gross with no rounding drift.
    """
    gross = Decimal(gross).quantize(_CENT, rounding=ROUND_HALF_UP)
    if is_department:
        return gross, Decimal("0.00")

    department_share = (gross * ratio.department_pct / 100).quantize(
        _CENT, rounding=ROUND_HALF_UP
    )
    farmer_share = gross - department_share
    return department_share, farmer_share


def get_effective_ratio(at) -> CommissionRatio | None:
    """The CommissionRatio in effect at instant `at` (§7) — never the current one."""
    return (
        CommissionRatio.objects.filter(effective_from__lte=at)
        .order_by("-effective_from")
        .first()
    )


@transaction.atomic
def record_payment_confirmed(order, payment_ref: str = "") -> list[LedgerEntry]:
    """Write the immutable ledger rows for a money-confirmed order (§6, §8).

    One LedgerEntry per order item, split with the ratio that was effective at the
    order's time. Idempotent: if the order is already in the ledger, does nothing.
    Caller is responsible for the COD-cash timing rule (only call once the cash is
    reconciled, never merely on delivery).
    """
    if LedgerEntry.objects.filter(order=order).exists():
        return []

    # A voided order was never a real sale, and a test order was the office
    # trying the app. Neither is the department's money, and the ledger is
    # append-only, so the time to keep them out is before anything is written.
    if not order.counts_for_money:
        return []

    ratio = get_effective_ratio(order.created_at)
    if ratio is None:
        raise ValueError("No commission ratio is in effect for this order.")

    entries: list[LedgerEntry] = []
    for fulfilment in order.fulfilments.select_related("seller").all():
        for item in fulfilment.items.select_related("listing").all():
            department_share, farmer_share = compute_split(
                item.line_total, ratio, is_department=item.listing.is_department
            )
            entries.append(
                LedgerEntry.objects.create(
                    order=order,
                    fulfilment=fulfilment,
                    listing=item.listing,
                    seller=fulfilment.seller,
                    gross_amount=item.line_total,
                    department_share=department_share,
                    farmer_share=farmer_share,
                    payment_mode=order.payment_mode,
                    payment_ref=payment_ref,
                    ratio_version=ratio,
                )
            )
    return entries


def verify_chain() -> dict:
    """Walk the hash chain; report the first broken row, if any (§8)."""
    prev = GENESIS_HASH
    for entry in LedgerEntry.objects.order_by("id"):
        if entry.prev_hash != prev or entry.row_hash != entry.compute_hash():
            return {"valid": False, "broken_at": entry.id}
        prev = entry.row_hash
    return {"valid": True, "broken_at": None}
