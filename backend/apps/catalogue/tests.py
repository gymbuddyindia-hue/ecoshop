"""Catalogue API permission tests — server-side enforcement of §3.

These are the Phase 1 exit criterion: roles are enforced by tests.
"""

from __future__ import annotations

from decimal import Decimal

from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from apps.accounts.models import Role, User
from apps.listings.models import Listing

from .models import CatalogueItem, Section, Unit


class CatalogueFixtureMixin:
    def setUp(self):
        super().setUp()
        self.primary = User.objects.create_user(
            phone="9000000001", role=Role.PRIMARY_CONTROLLER, password="pass12"
        )
        self.secondary = User.objects.create_user(
            phone="9000000002", role=Role.SECONDARY_CONTROLLER, password="pass12"
        )
        self.farmer = User.objects.create_user(
            phone="9000000003", role=Role.FARMER, password="pass12"
        )
        self.customer = User.objects.create_customer(
            phone="9000000004", password="pass12"
        )
        self.section = Section.objects.get(slug="fruits-vegetables")


class SectionReadTests(CatalogueFixtureMixin, APITestCase):
    def test_unauthenticated_cannot_read(self):
        resp = self.client.get(reverse("catalogue:section-list"))
        self.assertEqual(resp.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_customer_can_read_sections(self):
        self.client.force_authenticate(self.customer)
        resp = self.client.get(reverse("catalogue:section-list"))
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(resp.data["results"]), 4)

    def test_sections_are_read_only(self):
        self.client.force_authenticate(self.primary)
        resp = self.client.post(
            reverse("catalogue:section-list"),
            {"slug": "new", "name_en": "x", "name_ml": "x"},
        )
        self.assertEqual(resp.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)


class UnitPermissionTests(CatalogueFixtureMixin, APITestCase):
    def _create_unit(self, name="Kg"):
        return Unit.objects.create(name=name, created_by=self.primary)

    def test_customer_cannot_create_unit(self):
        self.client.force_authenticate(self.customer)
        resp = self.client.post(reverse("catalogue:unit-list"), {"name": "Kg"})
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_farmer_cannot_create_unit(self):
        self.client.force_authenticate(self.farmer)
        resp = self.client.post(reverse("catalogue:unit-list"), {"name": "Kg"})
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_secondary_can_create_unit(self):
        self.client.force_authenticate(self.secondary)
        resp = self.client.post(reverse("catalogue:unit-list"), {"name": "Kg"})
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Unit.objects.get(name="Kg").created_by, self.secondary)

    def test_secondary_cannot_delete_unit(self):
        unit = self._create_unit()
        self.client.force_authenticate(self.secondary)
        resp = self.client.delete(reverse("catalogue:unit-detail", args=[unit.id]))
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_primary_can_delete_unit(self):
        unit = self._create_unit()
        self.client.force_authenticate(self.primary)
        resp = self.client.delete(reverse("catalogue:unit-detail", args=[unit.id]))
        self.assertEqual(resp.status_code, status.HTTP_204_NO_CONTENT)

    def test_deleting_referenced_unit_returns_conflict(self):
        unit = self._create_unit()
        CatalogueItem.objects.create(
            section=self.section,
            name_en="Potato",
            name_ml="ഉരുളക്കിഴങ്ങ്",
            default_unit=unit,
            created_by=self.primary,
        )
        self.client.force_authenticate(self.primary)
        resp = self.client.delete(reverse("catalogue:unit-detail", args=[unit.id]))
        self.assertEqual(resp.status_code, status.HTTP_409_CONFLICT)


class CatalogueItemPermissionTests(CatalogueFixtureMixin, APITestCase):
    def setUp(self):
        super().setUp()
        self.unit = Unit.objects.create(name="Kg", created_by=self.primary)

    def _payload(self):
        return {
            "section": self.section.id,
            "name_en": "Potato",
            "name_ml": "ഉരുളക്കിഴങ്ങ്",
            "default_unit": self.unit.id,
        }

    def test_controller_can_create_item(self):
        self.client.force_authenticate(self.secondary)
        resp = self.client.post(reverse("catalogue:catalogueitem-list"), self._payload())
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resp.data["created_by"], self.secondary.id)

    def test_farmer_can_read_but_not_create_item(self):
        CatalogueItem.objects.create(
            section=self.section,
            name_en="Potato",
            name_ml="ഉരുളക്കിഴങ്ങ്",
            default_unit=self.unit,
            created_by=self.primary,
        )
        self.client.force_authenticate(self.farmer)
        read = self.client.get(reverse("catalogue:catalogueitem-list"))
        self.assertEqual(read.status_code, status.HTTP_200_OK)
        self.assertEqual(len(read.data["results"]), 1)

        write = self.client.post(reverse("catalogue:catalogueitem-list"), self._payload())
        self.assertEqual(write.status_code, status.HTTP_403_FORBIDDEN)


class CatalogueItemDeletionTests(CatalogueFixtureMixin, APITestCase):
    """An item that has been listed for sale is referenced by listings, and
    through them by past orders. Removing it is refused with a reason, never
    with a database error."""

    def setUp(self):
        super().setUp()
        self.unit = Unit.objects.create(name="Kg", created_by=self.primary)
        self.item = CatalogueItem.objects.create(
            section=self.section, name_en="Potato", name_ml="ഉരുളക്കിഴങ്ങ്",
            default_unit=self.unit, created_by=self.primary,
        )

    def _url(self):
        return reverse("catalogue:catalogueitem-detail", args=[self.item.id])

    def test_unused_item_can_be_deleted(self):
        self.client.force_authenticate(self.primary)
        resp = self.client.delete(self._url())
        self.assertEqual(resp.status_code, status.HTTP_204_NO_CONTENT)

    def test_a_listed_item_is_hidden_rather_than_deleted(self):
        """Listings reference it and orders reference those listings, so it is
        kept and taken out of use instead of leaving a hole in the history."""
        Listing.objects.create(
            catalogue_item=self.item, seller=self.farmer, unit=self.unit,
            proposed_price=Decimal("40.00"), stock_qty=Decimal("10"),
            allow_home_delivery=True,
        )
        self.client.force_authenticate(self.primary)
        resp = self.client.delete(self._url())

        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertIn("hidden", resp.data["detail"])
        self.item.refresh_from_db()
        self.assertFalse(self.item.is_active)
        self.assertTrue(CatalogueItem.objects.filter(pk=self.item.pk).exists())
