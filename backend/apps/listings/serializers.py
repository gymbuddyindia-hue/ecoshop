"""Serializers for the listings domain (blueprint §4, §5)."""

from __future__ import annotations

from django.conf import settings
from rest_framework import serializers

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
    item_name = serializers.CharField(source="catalogue_item.name_en", read_only=True)
    section = serializers.CharField(source="catalogue_item.section.slug", read_only=True)
    seller_name = serializers.CharField(source="seller.name", read_only=True)
    unit_name = serializers.CharField(source="unit.name", read_only=True)

    class Meta:
        model = Listing
        fields = [
            "id",
            "catalogue_item",
            "item_name",
            "section",
            "seller",
            "seller_name",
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

    def get_photos(self, obj: Listing):
        """Customers only ever see verified photos. The owning farmer and
        controllers see every photo (so a farmer can tell a pending upload is
        still under review)."""
        request = self.context.get("request")
        user = getattr(request, "user", None)
        can_see_all = bool(
            user
            and user.is_authenticated
            and (user.is_controller or obj.seller_id == user.id)
        )
        photos = obj.photos.all()
        if not can_see_all:
            photos = [p for p in photos if p.is_approved]
        return ListingPhotoSerializer(photos, many=True, context=self.context).data


class ListingWriteSerializer(serializers.ModelSerializer):
    """Create/update payload. Role-specific rules are applied in the view; this
    only exposes the fields a seller is allowed to set. Pricing approval and
    status transitions go through dedicated actions, never here.
    """

    class Meta:
        model = Listing
        fields = [
            "catalogue_item",
            "unit",
            "proposed_price",
            "stock_qty",
            "description",
            "is_department",
        ]

    def validate(self, attrs):
        item = attrs.get("catalogue_item") or getattr(self.instance, "catalogue_item", None)
        user = self.context["request"].user
        # Farmers may only list in farmer-allowed sections (§2) and never as a
        # department listing.
        if user.is_farmer:
            if item and not item.section.farmer_allowed:
                raise serializers.ValidationError(
                    {"catalogue_item": "Farmers cannot list in this section."}
                )
            attrs["is_department"] = False
        return attrs


class ApproveSerializer(serializers.Serializer):
    """Controller sets the final price and takes the listing live (§5)."""

    approved_price = serializers.DecimalField(
        max_digits=10, decimal_places=2, min_value=0, required=False
    )

    def validate(self, attrs):
        listing: Listing = self.context["listing"]
        if listing.status not in {ListingStatus.PENDING, ListingStatus.LIVE}:
            raise serializers.ValidationError(
                f"A {listing.get_status_display()} listing cannot be approved."
            )
        # Default to the farmer's proposed price if no override is supplied.
        attrs.setdefault("approved_price", listing.proposed_price)
        return attrs


class PullSerializer(serializers.Serializer):
    """Soft delist with a one-line reason for the action log (§5 decision 4)."""

    reason = serializers.CharField(max_length=255)
