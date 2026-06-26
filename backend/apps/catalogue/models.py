"""Catalogue domain: Section, Unit, CatalogueItem (blueprint §4).

The CatalogueItem is the master record (e.g. "Potato"). Farmers select from it
and never free-type item names — this is what makes stock aggregation possible.
"""

from __future__ import annotations

from django.conf import settings
from django.db import models


class Section(models.Model):
    """Fixed set of 4, not user-creatable. Seeded via data migration.

    `farmer_allowed` encodes §2: farmers may list in 3 of the 4 sections, never
    Inputs / Micro-Nutrients.
    """

    slug = models.SlugField(unique=True)
    name_ml = models.CharField("Name (Malayalam)", max_length=100)
    name_en = models.CharField("Name (English)", max_length=100)
    farmer_allowed = models.BooleanField(default=True)
    order_index = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["order_index"]

    def __str__(self) -> str:
        return self.name_en


class Unit(models.Model):
    """Measurement unit (Nos, Kg, Grams, ...). Extensible by controllers.

    Price is always INR and is never a unit. Soft-deactivated via is_active;
    only the Primary Controller may delete a unit (enforced at the API layer, §3).
    """

    name = models.CharField(max_length=50, unique=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="units_created",
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self) -> str:
        return self.name


class CatalogueItem(models.Model):
    """Master item farmers list against (e.g. the canonical "Potato")."""

    section = models.ForeignKey(
        Section, on_delete=models.PROTECT, related_name="items"
    )
    name_ml = models.CharField("Name (Malayalam)", max_length=150)
    name_en = models.CharField("Name (English)", max_length=150)
    default_unit = models.ForeignKey(
        Unit, on_delete=models.PROTECT, related_name="catalogue_items"
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="catalogue_items_created",
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name_en"]
        indexes = [models.Index(fields=["section"])]

    def __str__(self) -> str:
        return f"{self.name_en} ({self.section.name_en})"
