"""Ledger domain: CommissionRatio, LedgerEntry (blueprint §7, §8).

The ledger is append-only and tamper-evident: each row stores a hash of its own
data plus the previous row's hash, forming a chain. No update or delete path is
exposed at the application layer — both are blocked in code here, in addition to
not being offered in any API or dashboard view.
"""

from __future__ import annotations

import hashlib

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models

from apps.orders.models import PaymentMode

GENESIS_HASH = "0" * 64


class CommissionRatio(models.Model):
    """Effective-dated, versioned commission split (§7).

    Past orders keep the ratio that was effective at their time, so a later change
    never retroactively alters historic splits.
    """

    department_pct = models.PositiveSmallIntegerField(
        default=settings.DEFAULT_DEPARTMENT_PCT
    )
    farmer_pct = models.PositiveSmallIntegerField(default=settings.DEFAULT_FARMER_PCT)
    effective_from = models.DateTimeField()
    # Null for the seeded system default; a real controller for every later change.
    set_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="commission_ratios_set",
        null=True,
        blank=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-effective_from"]
        get_latest_by = "effective_from"

    def __str__(self) -> str:
        return f"{self.department_pct}/{self.farmer_pct} from {self.effective_from:%Y-%m-%d}"


class LedgerEntryManager(models.Manager):
    def chain_tip_hash(self) -> str:
        """Hash of the most recent entry, or the genesis hash if empty."""
        last = self.order_by("-id").values_list("row_hash", flat=True).first()
        return last or GENESIS_HASH


class LedgerEntry(models.Model):
    """Immutable, hash-chained financial record. One row per money-confirmed event."""

    timestamp = models.DateTimeField(auto_now_add=True)

    order = models.ForeignKey(
        "orders.Order", on_delete=models.PROTECT, related_name="ledger_entries"
    )
    fulfilment = models.ForeignKey(
        "orders.Fulfilment", on_delete=models.PROTECT, related_name="ledger_entries"
    )
    listing = models.ForeignKey(
        "listings.Listing", on_delete=models.PROTECT, related_name="ledger_entries"
    )
    seller = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="ledger_entries"
    )

    gross_amount = models.DecimalField(
        max_digits=12, decimal_places=2, validators=[MinValueValidator(0)]
    )
    department_share = models.DecimalField(
        max_digits=12, decimal_places=2, validators=[MinValueValidator(0)]
    )
    farmer_share = models.DecimalField(
        max_digits=12, decimal_places=2, validators=[MinValueValidator(0)]
    )

    payment_mode = models.CharField(max_length=20, choices=PaymentMode.choices)
    payment_ref = models.CharField(max_length=120, blank=True)
    ratio_version = models.ForeignKey(
        CommissionRatio, on_delete=models.PROTECT, related_name="ledger_entries"
    )

    prev_hash = models.CharField(max_length=64)
    row_hash = models.CharField(max_length=64, unique=True)

    objects = LedgerEntryManager()

    class Meta:
        ordering = ["id"]
        verbose_name_plural = "ledger entries"
        indexes = [
            models.Index(fields=["order"]),
            models.Index(fields=["seller"]),
            models.Index(fields=["timestamp"]),
        ]

    def __str__(self) -> str:
        return f"Ledger #{self.pk} order #{self.order_id} gross {self.gross_amount}"

    # --- Hash chain ---
    def compute_hash(self) -> str:
        payload = "|".join(
            str(part)
            for part in (
                self.order_id,
                self.fulfilment_id,
                self.listing_id,
                self.seller_id,
                self.gross_amount,
                self.department_share,
                self.farmer_share,
                self.payment_mode,
                self.payment_ref,
                self.ratio_version_id,
                self.prev_hash,
            )
        )
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    def save(self, *args, **kwargs):
        # Append-only: forbid updates entirely.
        if self.pk is not None:
            raise PermissionError("LedgerEntry rows are immutable and cannot be updated.")
        if not self.prev_hash:
            self.prev_hash = type(self).objects.chain_tip_hash()
        self.row_hash = self.compute_hash()
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionError("LedgerEntry rows are immutable and cannot be deleted.")
