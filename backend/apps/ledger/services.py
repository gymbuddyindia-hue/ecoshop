"""Commission computation (blueprint §7).

Department items are 100% department. Farmer items split by the CommissionRatio
that was effective at the time of the order — callers pass that ratio in, never
the current one.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

from django.db import transaction
from django.db.models import Sum
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.accounts.models import User

from .models import GENESIS_HASH, CommissionRatio, LedgerEntry, Payout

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


def farmer_balances() -> list[dict]:
    """What each farmer has earned, been paid, and is still owed.

    Deliberately all-time, and deliberately not affected by the date filters on
    the Reports page. Those filters answer "what happened in March"; this
    answers "what do we owe this person today", which is the question somebody
    is holding cash to settle. Making it depend on a date range is what left
    the office reading the same total every month and guessing which periods
    they had already covered.

    Cancelled payouts and orders that never counted (void, test) drop out of
    both sides, so the arithmetic always closes.
    """
    earned = (
        LedgerEntry.objects.exclude(order__is_void=True)
        .exclude(order__is_test=True)
        .filter(farmer_share__gt=0)
        .values("seller", "seller__name", "seller__phone")
        .annotate(total=Sum("farmer_share"))
    )
    paid = (
        Payout.objects.filter(is_cancelled=False)
        .values("seller")
        .annotate(total=Sum("amount"))
    )
    paid_by_seller = {row["seller"]: row["total"] for row in paid}

    rows = []
    for row in earned:
        seller_id = row["seller"]
        total_earned = row["total"] or Decimal("0.00")
        total_paid = paid_by_seller.pop(seller_id, Decimal("0.00"))
        rows.append(
            {
                "seller": seller_id,
                "seller_name": row["seller__name"],
                "seller_phone": row["seller__phone"],
                "total_earned": total_earned,
                "total_paid": total_paid,
                "outstanding": total_earned - total_paid,
            }
        )

    # Anyone paid without having earned anything the ledger knows about. Rare,
    # and always worth someone looking at, so it is shown rather than dropped.
    for seller_id, total_paid in paid_by_seller.items():
        seller = User.objects.filter(pk=seller_id).first()
        rows.append(
            {
                "seller": seller_id,
                "seller_name": getattr(seller, "name", ""),
                "seller_phone": getattr(seller, "phone", ""),
                "total_earned": Decimal("0.00"),
                "total_paid": total_paid,
                "outstanding": -total_paid,
            }
        )

    rows.sort(key=lambda r: (-r["outstanding"], r["seller_name"] or ""))
    return rows


@transaction.atomic
def cancel_payout(payout: Payout, *, cancelled_by, reason: str) -> Payout:
    """Strike out a payment record made in error.

    The row is kept and marked. A payment that appeared in the record and then
    vanished from it is exactly what an audit is looking for, so the mistake
    and the correction both stay visible. What the farmer is owed goes back up
    by the amount, because as far as the record is concerned they were never
    given it.
    """
    if payout.is_cancelled:
        raise ValidationError("This payment record has already been cancelled.")

    reason = (reason or "").strip()
    if not reason:
        raise ValidationError("Please say why this payment record is being cancelled.")

    payout.is_cancelled = True
    payout.cancel_reason = reason
    payout.cancelled_at = timezone.now()
    payout.cancelled_by = cancelled_by
    payout.save(
        update_fields=["is_cancelled", "cancel_reason", "cancelled_at", "cancelled_by"]
    )
    return payout


def verify_chain() -> dict:
    """Walk the hash chain; report the first broken row, if any (§8)."""
    prev = GENESIS_HASH
    for entry in LedgerEntry.objects.order_by("id"):
        if entry.prev_hash != prev or entry.row_hash != entry.compute_hash():
            return {"valid": False, "broken_at": entry.id}
        prev = entry.row_hash
    return {"valid": True, "broken_at": None}
