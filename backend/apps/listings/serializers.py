"""Serializers for the listings domain (blueprint §4, §5)."""

from __future__ import annotations

from decimal import Decimal

from django.conf import settings
from rest_framework import serializers

from apps.accounts.models import User

from .models import MAX_PHOTOS_PER_LISTING, Listing, ListingPhoto, ListingStatus


class ListingPhotoSerializer(serializers.ModelSerializer):
    class Meta:
        model = ListingPhoto
        fields = ["id", "image", "order_index", "is_approved"]
        read_only_fields = ["id", "is_approved"]

    def validate_image(self, image):
        # Cap the upload size so a hostile client can't fill the disk / run up
        # object-storage costs with oversized files.
        limit = settings.MAX_LISTING_PHOTO_BYTES
        if image.size > limit:
            raise serializers.ValidationError(
                f"Photo is too large. Please keep it under {limit // (1024 * 1024)} MB."
            )
        return image


class PendingPhotoSerializer(serializers.ModelSerializer):
    """A photo awaiting verification, with the context the controller needs to
    decide (which listing, whose, still live?)."""

    listing = serializers.IntegerField(source="listing_id", read_only=True)
    item_name = serializers.CharField(source="listing.catalogue_item.name_en", read_only=True)
    seller_name = serializers.CharField(source="listing.seller.name", read_only=True)
    listing_status = serializers.CharField(source="listing.status", read_only=True)

    class Meta:
        model = ListingPhoto
        fields = ["id", "image", "listing", "item_name", "seller_name", "listing_status", "created_at"]
        read_only_fields = fields


class ListingSerializer(serializers.ModelSerializer):
    """Read representation, with nested photos and friendly labels."""

    photos = serializers.SerializerMethodField()
    stock_qty = serializers.SerializerMethodField()
    item_name = serializers.CharField(source="catalogue_item.name_en", read_only=True)
    # The Malayalam name, shown under the English one wherever produce is
    # offered. The office already types it into the catalogue, and most people
    # buying here read Malayalam first and English second; leaving it out of the
    # shop made them work out "Amaranthus" from a photograph.
    item_name_ml = serializers.CharField(source="catalogue_item.name_ml", read_only=True)
    section = serializers.CharField(source="catalogue_item.section.slug", read_only=True)
    seller_name = serializers.CharField(source="seller.name", read_only=True)
    # Present only when a controller listed on the farmer's behalf.
    listed_by_name = serializers.CharField(source="listed_by.name", read_only=True, default=None)
    unit_name = serializers.CharField(source="unit.name", read_only=True)
    delivery_options = serializers.ListField(
        child=serializers.CharField(), read_only=True
    )

    class Meta:
        model = Listing
        fields = [
            "id",
            "catalogue_item",
            "item_name",
            "item_name_ml",
            "section",
            # How this produce can reach a customer. Empty means the controller
            # has not said yet, and the shop leaves it out entirely.
            "allow_pickup_farmer",
            "allow_pickup_office",
            "allow_home_delivery",
            "delivery_options",
            "seller",
            "seller_name",
            "listed_by",
            "listed_by_name",
            "is_department",
            "unit",
            "unit_name",
            "proposed_price",
            "approved_price",
            "stock_qty",
            "description",
            "status",
            "pull_reason",
            "photos",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

    def _sees_private_fields(self, obj: Listing) -> bool:
        """Controllers and the seller themselves see the full record; a customer
        sees only what a shopfront should show."""
        request = self.context.get("request")
        user = getattr(request, "user", None)
        return bool(
            user
            and user.is_authenticated
            and (user.is_controller or obj.seller_id == user.id)
        )

    def get_stock_qty(self, obj: Listing):
        """Remaining stock is not customer-facing (§4): it exposes how much a
        farmer is holding and turns the shop into a scarcity race. The seller and
        the office see the real figure; a customer learns the number only at the
        point it limits their own purchase, through the check-quantity action.
        """
        return str(obj.stock_qty) if self._sees_private_fields(obj) else None

    def get_photos(self, obj: Listing):
        """Customers only ever see verified photos. The owning farmer and
        controllers see every photo (so a farmer can tell a pending upload is
        still under review)."""
        can_see_all = self._sees_private_fields(obj)
        photos = obj.photos.all()
        if not can_see_all:
            photos = [p for p in photos if p.is_approved]
        return ListingPhotoSerializer(photos, many=True, context=self.context).data


class ListingWriteSerializer(serializers.ModelSerializer):
    """Create/update payload. Role-specific rules are applied in the view; this
    only exposes the fields a seller is allowed to set. Pricing approval and
    status transitions go through dedicated actions, never here.

    on_behalf_of lets a controller list produce for a farmer who cannot use the
    app (§3): the seller becomes that farmer, but the controller is the pricing
    authority so the listing goes live immediately (handled in the view).
    """

    # Write-only; a controller passes a farmer's id to list on their behalf.
    on_behalf_of = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.all(), required=False, write_only=True, allow_null=True
    )

    class Meta:
        model = Listing
        fields = [
            "catalogue_item",
            "unit",
            "proposed_price",
            "stock_qty",
            "description",
            "is_department",
            "on_behalf_of",
        ]

    def validate(self, attrs):
        item = attrs.get("catalogue_item") or getattr(self.instance, "catalogue_item", None)
        user = self.context["request"].user
        # Farmers may only list in farmer-allowed sections (§2) and never as a
        # department listing or on someone else's behalf.
        if user.is_farmer:
            if item and not item.section.farmer_allowed:
                raise serializers.ValidationError(
                    {"catalogue_item": "Farmers cannot list in this section."}
                )
            attrs["is_department"] = False
            attrs.pop("on_behalf_of", None)
            return attrs

        # Controller path: an on-behalf listing is a farmer's produce, so it may
        # not also be flagged as department stock, and the target must be a farmer.
        on_behalf_of = attrs.get("on_behalf_of")
        if on_behalf_of is not None:
            if attrs.get("is_department"):
                raise serializers.ValidationError(
                    {"on_behalf_of": "A department item cannot also be listed for a farmer."}
                )
            if not on_behalf_of.is_farmer:
                raise serializers.ValidationError(
                    {"on_behalf_of": "You can only list on behalf of a farmer."}
                )
            if not on_behalf_of.is_active:
                raise serializers.ValidationError(
                    {"on_behalf_of": "That farmer account is inactive."}
                )
            if item and not item.section.farmer_allowed:
                raise serializers.ValidationError(
                    {"catalogue_item": "Farmers cannot sell in this section."}
                )
        return attrs


class DeliveryOptionsSerializer(serializers.Serializer):
    """Which of the three ways this produce may reach a customer.

    A controller sets them per listing, because the answer is per listing: a
    farmer who cannot travel this week can still sell at the farm gate, and
    some department stock is collection-only.

    All three false is refused. A listing nobody can receive is not a listing,
    and saying so here is kinder than letting it sit silently unbuyable.
    """

    allow_pickup_farmer = serializers.BooleanField()
    allow_pickup_office = serializers.BooleanField()
    allow_home_delivery = serializers.BooleanField()

    def validate(self, attrs):
        if not any(attrs.values()):
            raise serializers.ValidationError(
                "Choose at least one way the customer can receive this. With "
                "none chosen it cannot be sold."
            )
        return attrs


class ApproveSerializer(serializers.Serializer):
    """Controller sets the final price and takes the listing live (§5).

    The delivery options come with it: approving is the moment somebody who
    knows the produce decides how it can be handed over, and a listing that
    goes live without them would be on sale with no way to receive it.
    """

    approved_price = serializers.DecimalField(
        max_digits=10, decimal_places=2, min_value=0, required=False
    )
    allow_pickup_farmer = serializers.BooleanField(required=False)
    allow_pickup_office = serializers.BooleanField(required=False)
    allow_home_delivery = serializers.BooleanField(required=False)

    def validate(self, attrs):
        listing: Listing = self.context["listing"]
        if listing.status not in {ListingStatus.PENDING, ListingStatus.LIVE}:
            raise serializers.ValidationError(
                f"A {listing.get_status_display()} listing cannot be approved."
            )
        # Default to the farmer's proposed price if no override is supplied.
        attrs.setdefault("approved_price", listing.proposed_price)

        # Delivery options are optional on the request but must end up set:
        # anything already on the listing counts, so re-approving a live listing
        # to change its price does not force them to be retyped.
        chosen = {
            field: attrs.get(field, getattr(listing, field))
            for field in (
                "allow_pickup_farmer",
                "allow_pickup_office",
                "allow_home_delivery",
            )
        }
        if not any(chosen.values()):
            raise serializers.ValidationError(
                "Choose at least one way the customer can receive this before "
                "putting it on sale."
            )
        attrs.update(chosen)
        return attrs


class QuantityCheckSerializer(serializers.Serializer):
    """A shopper asking whether they can buy this much of a listing (§4)."""

    qty = serializers.DecimalField(
        max_digits=10, decimal_places=2, min_value=Decimal("0.01")
    )


class PullSerializer(serializers.Serializer):
    """Soft delist with a one-line reason for the action log (§5 decision 4)."""

    reason = serializers.CharField(max_length=255)
