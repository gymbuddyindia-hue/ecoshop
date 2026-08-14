"""How far apart two pincodes are.

Straight-line distance between the coordinates a controller recorded against
each serviceable pincode. No outside service is called: a mapping API would give
real road distance, but it costs money per lookup and would put a network call
in the middle of checkout, where a slow or failed response would stop someone
buying vegetables.

Straight line under-reads road distance, typically by a fifth or so in this
terrain. That is a known bias, not an accident: it is consistent, and the
department sets the band prices knowing what they are pricing. Erring low also
errs in the customer's favour, which is the right way round to be wrong.
"""

from __future__ import annotations

import math
from decimal import Decimal

EARTH_RADIUS_KM = 6371.0088


def haversine_km(lat1, lon1, lat2, lon2) -> Decimal:
    """Great-circle distance in km between two points, to two decimal places."""
    p1, p2 = math.radians(float(lat1)), math.radians(float(lat2))
    dp = math.radians(float(lat2) - float(lat1))
    dl = math.radians(float(lon2) - float(lon1))
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    km = 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(a))
    return Decimal(f"{km:.2f}")


def distance_between_areas(origin, destination) -> Decimal | None:
    """Distance between two ServiceableArea rows, or None if either is unlocated.

    Returning None rather than zero matters: zero would read as "next door" and
    quietly hand out free delivery, whereas None lets the caller fall back to
    the department's own per-pincode terms and charge something sensible.
    """
    if origin is None or destination is None:
        return None
    if origin.latitude is None or origin.longitude is None:
        return None
    if destination.latitude is None or destination.longitude is None:
        return None
    return haversine_km(
        origin.latitude, origin.longitude, destination.latitude, destination.longitude
    )
