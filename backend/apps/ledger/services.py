"""Commission computation (blueprint §7).

Department items are 100% department. Farmer items split by the CommissionRatio
that was effective at the time of the order — callers pass that ratio in, never
the current one.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

from .models import CommissionRatio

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
