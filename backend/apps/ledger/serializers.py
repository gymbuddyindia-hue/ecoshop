"""Serializers for the ledger domain (blueprint §7, §8)."""

from __future__ import annotations

from rest_framework import serializers

from .models import CommissionRatio, LedgerEntry


class CommissionRatioSerializer(serializers.ModelSerializer):
    class Meta:
        model = CommissionRatio
        fields = [
            "id",
            "department_pct",
            "farmer_pct",
            "effective_from",
            "set_by",
            "created_at",
        ]
        read_only_fields = ["id", "set_by", "created_at"]
        extra_kwargs = {"effective_from": {"required": False}}

    def validate(self, attrs):
        dept = attrs.get("department_pct")
        farmer = attrs.get("farmer_pct")
        if dept is not None and farmer is not None and dept + farmer != 100:
            raise serializers.ValidationError(
                "department_pct and farmer_pct must sum to 100."
            )
        return attrs


class LedgerEntrySerializer(serializers.ModelSerializer):
    """Strictly read-only — the ledger is never editable (§8)."""

    seller_name = serializers.CharField(source="seller.name", read_only=True)
    item_name = serializers.CharField(
        source="listing.catalogue_item.name_en", read_only=True
    )
    section = serializers.CharField(
        source="listing.catalogue_item.section.slug", read_only=True
    )

    class Meta:
        model = LedgerEntry
        fields = [
            "id",
            "timestamp",
            "order",
            "fulfilment",
            "listing",
            "item_name",
            "section",
            "seller",
            "seller_name",
            "gross_amount",
            "department_share",
            "farmer_share",
            "payment_mode",
            "payment_ref",
            "ratio_version",
            "prev_hash",
            "row_hash",
        ]
        read_only_fields = fields
