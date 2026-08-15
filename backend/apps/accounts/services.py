"""What removing a farmer actually has to do.

Kept here rather than in a view because two places need it: a Primary
Controller doing it directly, and the approvals app carrying it out later when
one is allowed. Both must do the same three things, or "removed" would mean
something different depending on who pressed the button.
"""

from __future__ import annotations

from django.db import transaction

from apps.listings.models import Listing, ListingStatus

from .sessions import revoke_all_sessions

# Statuses that mean a customer could still reach this produce.
ON_SALE = (ListingStatus.LIVE, ListingStatus.OUT_OF_STOCK, ListingStatus.PENDING)


@transaction.atomic
def deactivate_farmer(farmer, *, reason: str = "") -> int:
    """Close a farmer's account and take their produce out of the shop.

    Deactivating alone used to leave their listings live, so a customer could
    buy from a farmer who could no longer sign in to see the order, let alone
    deliver it. Their produce is pulled instead: a soft delist, so the listings
    and every order against them are kept, and putting the farmer back is a
    matter of relisting rather than retyping.

    Returns how many listings were pulled.
    """
    farmer.is_active = False
    farmer.save(update_fields=["is_active"])

    pulled = Listing.objects.filter(seller=farmer, status__in=ON_SALE).update(
        status=ListingStatus.PULLED,
        pull_reason=(reason or "The farmer was removed from Eco-Shop.")[:255],
    )

    # The account is closed, so the phone it was signed in on must not stay
    # signed in. Same rule as a password reset.
    revoke_all_sessions(farmer)
    return pulled
