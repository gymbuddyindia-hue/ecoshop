from django.contrib import admin

from .models import CommissionRatio, LedgerEntry


@admin.register(CommissionRatio)
class CommissionRatioAdmin(admin.ModelAdmin):
    list_display = ["department_pct", "farmer_pct", "effective_from", "set_by", "created_at"]


@admin.register(LedgerEntry)
class LedgerEntryAdmin(admin.ModelAdmin):
    """Read-only: the ledger is append-only and never editable by anyone (§8)."""

    list_display = [
        "id",
        "timestamp",
        "order",
        "seller",
        "gross_amount",
        "department_share",
        "farmer_share",
        "payment_mode",
    ]
    list_filter = ["payment_mode", "timestamp"]
    search_fields = ["order__id", "seller__phone", "payment_ref"]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
