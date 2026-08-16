"""Serializers for the ledger domain (blueprint §7, §8)."""

from __future__ import annotations

from django.utils import timezone
from rest_framework import serializers

from apps.accounts.models import User

from .models import CommissionRatio, LedgerEntry, Payout, PayoutMethod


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


class PayoutSerializer(serializers.ModelSerializer):
    """A payment already made to a farmer. Read-only once written."""

    seller_name = serializers.SerializerMethodField()
    seller_phone = serializers.CharField(source="seller.phone", read_only=True)
    method_display = serializers.CharField(source="get_method_display", read_only=True)
    recorded_by_name = serializers.SerializerMethodField()

    class Meta:
        model = Payout
        fields = [
            "id",
            "seller",
            "seller_name",
            "seller_phone",
            "amount",
            "paid_on",
            "method",
            "method_display",
            "reference",
            "note",
            "recorded_by",
            "recorded_by_name",
            "created_at",
            "is_cancelled",
            "cancel_reason",
            "cancelled_at",
        ]
        read_only_fields = fields

    @staticmethod
    def _who(user) -> str:
        return (user.name or user.phone) if user else ""

    def get_seller_name(self, obj: Payout) -> str:
        return self._who(obj.seller)

    def get_recorded_by_name(self, obj: Payout) -> str:
        return self._who(obj.recorded_by)


class PayoutWriteSerializer(serializers.Serializer):
    """Recording a payment the office has already handed over.

    The amount is not checked against what the farmer is owed. Part payments
    are normal, and an office that has genuinely overpaid needs to be able to
    say so rather than be told it is impossible.
    """

    seller = serializers.PrimaryKeyRelatedField(queryset=User.objects.all())
    amount = serializers.DecimalField(max_digits=12, decimal_places=2)
    paid_on = serializers.DateField()
    method = serializers.ChoiceField(choices=PayoutMethod.choices)
    reference = serializers.CharField(max_length=120, required=False, allow_blank=True)
    note = serializers.CharField(max_length=255, required=False, allow_blank=True)

    def validate_seller(self, user: User) -> User:
        if not user.is_farmer:
            raise serializers.ValidationError("Payouts are only paid to farmers.")
        return user

    def validate_amount(self, value):
        if value <= 0:
            raise serializers.ValidationError("The amount must be more than zero.")
        return value

    def validate_paid_on(self, value):
        if value > timezone.localdate():
            raise serializers.ValidationError(
                "That date is in the future. Record a payment after it is made."
            )
        return value


class CancelPayoutSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=255)

    def validate_reason(self, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError(
                "Please say why this payment record is being cancelled."
            )
        return cleaned
