"""Listings domain: Listing, ListingPhoto (blueprint §4, §5).

One farmer's potato is one Listing — its own price, stock and photos. Department
items are Listings too, flagged with is_department (100% department commission).
A pulled listing is soft-delisted, never hard-deleted, so order and ledger
references survive.
"""

from __future__ import annotations

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models.signals import post_delete
from django.dispatch import receiver

from apps.catalogue.models import CatalogueItem, Unit

MAX_PHOTOS_PER_LISTING = 5


class ListingStatus(models.TextChoices):
    DRAFT = "draft", "Draft"
    PENDING = "pending", "Pending approval"
    LIVE = "live", "Live"
    OUT_OF_STOCK = "out_of_stock", "Out of stock"
    PULLED = "pulled", "Pulled / delisted"
    REJECTED = "rejected", "Rejected"


class Listing(models.Model):
    catalogue_item = models.ForeignKey(
        CatalogueItem, on_delete=models.PROTECT, related_name="listings"
    )
    seller = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="listings"
    )
    # Set when a controller lists on a farmer's behalf (§3): the seller is still
    # the farmer (their stock, their money share), but this records which
    # controller entered it, for the action log. Null for self-listed produce
    # and department stock.
    listed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="listed_on_behalf",
    )
    # True for department-owned stock (created by a controller); 100% commission.
    is_department = models.BooleanField(default=False)

    unit = models.ForeignKey(Unit, on_delete=models.PROTECT, related_name="listings")
    proposed_price = models.DecimalField(
        "Proposed price (INR)",
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(0)],
    )
    # Set by a controller on approval; null until the listing goes live.
    approved_price = models.DecimalField(
        "Approved price (INR)",
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(0)],
    )
    stock_qty = models.DecimalField(
        max_digits=10, decimal_places=2, validators=[MinValueValidator(0)]
    )
    # Seller's own note to buyers: how it's delivered (jug / bottle / bunch),
    # variety, freshness — anything a customer may need to know (§4).
    description = models.TextField(blank=True)

    status = models.CharField(
        max_length=20, choices=ListingStatus.choices, default=ListingStatus.DRAFT
    )
    # One-line reason captured on each pull, for the action log (§5 decision 4).
    pull_reason = models.CharField(max_length=255, blank=True)

    # --- How this particular produce can reach the customer ---------------
    #
    # Set by a controller per listing, because the answer is per listing. A
    # farmer who cannot get to town this week can still sell if buyers come to
    # the farm; some department stock is collection-only; most things allow
    # more than one. Three separate flags rather than one choice, since any
    # combination is legitimate.
    #
    # A listing with none of them ticked cannot be bought and is kept out of
    # the shop. That is deliberate: nobody should be able to order something
    # with no agreed way of getting it to them. New listings therefore start
    # closed and a controller opens them when approving.
    allow_pickup_farmer = models.BooleanField(
        "Customer collects from the farmer", default=False
    )
    allow_pickup_office = models.BooleanField(
        "Customer collects from the Eco-Shop", default=False
    )
    allow_home_delivery = models.BooleanField(
        "Delivered to the customer", default=False
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    @property
    def delivery_options(self) -> list[str]:
        """The ways this listing may be handed over, as DeliveryMethod values.

        Named to read the same as the customer's question: how can I get it?
        """
        options = []
        if self.allow_pickup_farmer:
            options.append("pickup_farmer")
        if self.allow_pickup_office:
            options.append("pickup_office")
        if self.allow_home_delivery:
            options.append("home_delivery")
        return options

    @property
    def is_sellable(self) -> bool:
        """Whether a customer could actually complete a purchase of this.

        Live is not enough on its own: with no way of handing it over, an
        order for it could never be fulfilled, so the shop does not offer it.
        """
        return self.status == ListingStatus.LIVE and bool(self.delivery_options)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["status"]),
            models.Index(fields=["catalogue_item"]),
            models.Index(fields=["seller"]),
        ]

    def __str__(self) -> str:
        return f"{self.catalogue_item.name_en} by {self.seller} [{self.status}]"

    @property
    def sale_price(self):
        """Price customers actually pay: approved if live, else None."""
        return self.approved_price


def listing_photo_path(instance: "ListingPhoto", filename: str) -> str:
    return f"listings/{instance.listing_id}/{filename}"


class ListingPhoto(models.Model):
    listing = models.ForeignKey(
        Listing, on_delete=models.CASCADE, related_name="photos"
    )
    image = models.ImageField(upload_to=listing_photo_path)
    order_index = models.PositiveSmallIntegerField(default=0)
    # Photos added to a live listing wait for controller verification before
    # customers see them; photos on a not-yet-live listing are reviewed together
    # with the listing itself, so they start approved (§5).
    is_approved = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["order_index"]

    def __str__(self) -> str:
        return f"Photo {self.order_index} of listing {self.listing_id}"


@receiver(post_delete, sender=ListingPhoto)
def _delete_photo_file(sender, instance, **kwargs):
    """Remove the underlying file when a photo row is deleted (e.g. a controller
    rejecting a pending photo). Django doesn't do this automatically, and left
    alone it would orphan bytes — which matters most for database file storage."""
    if instance.image:
        instance.image.delete(save=False)
