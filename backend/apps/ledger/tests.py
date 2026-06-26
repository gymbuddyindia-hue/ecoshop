"""Tests for the financial truth layer (blueprint §7, §8).

These cover the hard requirements: the ledger is append-only, tamper-evident via
a hash chain, and never editable; commission splits reconcile exactly to gross.
"""

from __future__ import annotations

from decimal import Decimal

from django.test import TestCase
from django.utils import timezone

from apps.accounts.models import Role, User
from apps.catalogue.models import CatalogueItem, Section, Unit
from apps.ledger.models import GENESIS_HASH, CommissionRatio, LedgerEntry
from apps.ledger.services import compute_split
from apps.listings.models import Listing, ListingStatus
from apps.orders.models import Fulfilment, Order, PaymentMode, PaymentStatus


class LedgerFixtureMixin:
    def setUp(self):
        super().setUp()
        self.primary = User.objects.create_user(
            phone="9000000001", role=Role.PRIMARY_CONTROLLER, password="pw", name="Officer"
        )
        self.farmer = User.objects.create_user(
            phone="9000000002", role=Role.FARMER, password="pw", name="Farmer"
        )
        self.customer = User.objects.create_customer(
            phone="9000000003", password="pw1234", name="Buyer"
        )

        self.unit = Unit.objects.create(name="Kg", created_by=self.primary)
        self.section = Section.objects.get(slug="fruits-vegetables")
        self.item = CatalogueItem.objects.create(
            section=self.section,
            name_en="Potato",
            name_ml="ഉരുളക്കിഴങ്ങ്",
            default_unit=self.unit,
            created_by=self.primary,
        )
        self.listing = Listing.objects.create(
            catalogue_item=self.item,
            seller=self.farmer,
            unit=self.unit,
            proposed_price=Decimal("40.00"),
            approved_price=Decimal("40.00"),
            stock_qty=Decimal("100"),
            status=ListingStatus.LIVE,
        )
        self.ratio = CommissionRatio.objects.create(
            department_pct=10,
            farmer_pct=90,
            effective_from=timezone.now(),
            set_by=self.primary,
        )
        self.order = Order.objects.create(
            customer=self.customer,
            payment_mode=PaymentMode.PREPAID,
            payment_status=PaymentStatus.CAPTURED,
            total=Decimal("400.00"),
        )
        self.fulfilment = Fulfilment.objects.create(order=self.order, seller=self.farmer)

    def make_entry(self, gross="400.00", **overrides):
        gross = Decimal(gross)
        dept, farmer = compute_split(gross, self.ratio, is_department=False)
        defaults = dict(
            order=self.order,
            fulfilment=self.fulfilment,
            listing=self.listing,
            seller=self.farmer,
            gross_amount=gross,
            department_share=dept,
            farmer_share=farmer,
            payment_mode=PaymentMode.PREPAID,
            payment_ref="pay_test",
            ratio_version=self.ratio,
        )
        defaults.update(overrides)
        return LedgerEntry.objects.create(**defaults)


class CommissionSplitTests(LedgerFixtureMixin, TestCase):
    def test_farmer_split_reconciles_to_gross(self):
        dept, farmer = compute_split(Decimal("400.00"), self.ratio, is_department=False)
        self.assertEqual(dept, Decimal("40.00"))
        self.assertEqual(farmer, Decimal("360.00"))
        self.assertEqual(dept + farmer, Decimal("400.00"))

    def test_department_item_is_full_department_share(self):
        dept, farmer = compute_split(Decimal("250.00"), self.ratio, is_department=True)
        self.assertEqual(dept, Decimal("250.00"))
        self.assertEqual(farmer, Decimal("0.00"))

    def test_odd_amount_has_no_rounding_drift(self):
        dept, farmer = compute_split(Decimal("33.33"), self.ratio, is_department=False)
        self.assertEqual(dept + farmer, Decimal("33.33"))


class LedgerHashChainTests(LedgerFixtureMixin, TestCase):
    def test_first_entry_links_to_genesis(self):
        entry = self.make_entry()
        self.assertEqual(entry.prev_hash, GENESIS_HASH)
        self.assertEqual(len(entry.row_hash), 64)

    def test_chain_links_consecutive_entries(self):
        first = self.make_entry()
        second = self.make_entry(gross="80.00")
        self.assertEqual(second.prev_hash, first.row_hash)

    def test_row_hash_is_deterministic_over_payload(self):
        entry = self.make_entry()
        self.assertEqual(entry.row_hash, entry.compute_hash())


class LedgerImmutabilityTests(LedgerFixtureMixin, TestCase):
    def test_update_is_blocked(self):
        entry = self.make_entry()
        entry.gross_amount = Decimal("999.00")
        with self.assertRaises(PermissionError):
            entry.save()

    def test_delete_is_blocked(self):
        entry = self.make_entry()
        with self.assertRaises(PermissionError):
            entry.delete()
