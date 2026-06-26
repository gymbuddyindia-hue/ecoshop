"""Tests for the financial truth layer (blueprint §7, §8).

These cover the hard requirements: the ledger is append-only, tamper-evident via
a hash chain, and never editable; commission splits reconcile exactly to gross.
"""

from __future__ import annotations

from decimal import Decimal

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from apps.accounts.models import Role, User
from apps.catalogue.models import CatalogueItem, Section, Unit
from apps.ledger.models import GENESIS_HASH, CommissionRatio, LedgerEntry
from apps.ledger.services import (
    compute_split,
    record_payment_confirmed,
    verify_chain,
)
from apps.listings.models import Listing, ListingStatus
from apps.orders.models import (
    Fulfilment,
    Order,
    OrderItem,
    PaymentMode,
    PaymentStatus,
)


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
        self.order_item = OrderItem.objects.create(
            fulfilment=self.fulfilment,
            listing=self.listing,
            qty=Decimal("10"),
            unit_price_at_purchase=Decimal("40.00"),
            line_total=Decimal("400.00"),
        )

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


class RecordPaymentTests(LedgerFixtureMixin, TestCase):
    def test_records_one_entry_per_item_with_correct_split(self):
        entries = record_payment_confirmed(self.order, payment_ref="pay_1")
        self.assertEqual(len(entries), 1)
        e = entries[0]
        self.assertEqual(e.gross_amount, Decimal("400.00"))
        self.assertEqual(e.department_share, Decimal("40.00"))
        self.assertEqual(e.farmer_share, Decimal("360.00"))
        self.assertEqual(e.payment_ref, "pay_1")

    def test_is_idempotent(self):
        record_payment_confirmed(self.order)
        again = record_payment_confirmed(self.order)
        self.assertEqual(again, [])
        self.assertEqual(LedgerEntry.objects.filter(order=self.order).count(), 1)

    def test_department_listing_full_share(self):
        self.listing.is_department = True
        self.listing.save()
        entries = record_payment_confirmed(self.order)
        self.assertEqual(entries[0].department_share, Decimal("400.00"))
        self.assertEqual(entries[0].farmer_share, Decimal("0.00"))

    def test_uses_ratio_effective_at_order_time(self):
        # A newer 20/80 ratio set AFTER the order must not affect it.
        CommissionRatio.objects.create(
            department_pct=20, farmer_pct=80,
            effective_from=timezone.now(), set_by=self.primary,
        )
        entries = record_payment_confirmed(self.order)
        self.assertEqual(entries[0].department_share, Decimal("40.00"))  # still 10%

    def test_verify_detects_direct_db_tampering(self):
        entry = record_payment_confirmed(self.order)[0]
        # Bypass the model save guard with a raw UPDATE — simulates someone editing
        # the database directly. The hash chain must catch it.
        LedgerEntry.objects.filter(id=entry.id).update(gross_amount=Decimal("9999.00"))
        result = verify_chain()
        self.assertFalse(result["valid"])
        self.assertEqual(result["broken_at"], entry.id)


class ConfirmPaymentActionTests(LedgerFixtureMixin, APITestCase):
    def test_controller_confirm_writes_ledger_and_captures(self):
        self.client.force_authenticate(self.primary)
        resp = self.client.post(reverse("orders:order-confirm-payment", args=[self.order.id]))
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data["ledger_entries_written"], 1)
        self.order.refresh_from_db()
        self.assertEqual(self.order.payment_status, PaymentStatus.CAPTURED)

    def test_farmer_cannot_confirm(self):
        self.client.force_authenticate(self.farmer)
        resp = self.client.post(reverse("orders:order-confirm-payment", args=[self.order.id]))
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(LedgerEntry.objects.count(), 0)

    def test_collect_cash_sets_awaiting_deposit(self):
        self.order.payment_mode = PaymentMode.COD_CASH
        self.order.save()
        self.client.force_authenticate(self.primary)
        resp = self.client.post(reverse("orders:order-collect-cash", args=[self.order.id]))
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.order.refresh_from_db()
        self.assertEqual(self.order.payment_status, PaymentStatus.AWAITING_DEPOSIT)

    def test_cod_cash_reconcile_writes_ledger(self):
        self.order.payment_mode = PaymentMode.COD_CASH
        self.order.save()
        self.client.force_authenticate(self.primary)
        self.client.post(reverse("orders:order-confirm-payment", args=[self.order.id]))
        self.order.refresh_from_db()
        self.assertEqual(self.order.payment_status, PaymentStatus.RECONCILED)
        self.assertEqual(LedgerEntry.objects.filter(order=self.order).count(), 1)


class CommissionRatioAPITests(LedgerFixtureMixin, APITestCase):
    def setUp(self):
        super().setUp()
        self.secondary = User.objects.create_user(
            phone="9000000009", role=Role.SECONDARY_CONTROLLER, password="pw"
        )

    def test_primary_can_add_ratio(self):
        self.client.force_authenticate(self.primary)
        resp = self.client.post(
            reverse("ledger:commissionratio-list"),
            {"department_pct": 20, "farmer_pct": 80},
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resp.data["set_by"], self.primary.id)

    def test_secondary_cannot_add_ratio(self):
        self.client.force_authenticate(self.secondary)
        resp = self.client.post(
            reverse("ledger:commissionratio-list"),
            {"department_pct": 20, "farmer_pct": 80},
        )
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_ratio_must_sum_to_100(self):
        self.client.force_authenticate(self.primary)
        resp = self.client.post(
            reverse("ledger:commissionratio-list"),
            {"department_pct": 30, "farmer_pct": 80},
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_secondary_can_read_current(self):
        self.client.force_authenticate(self.secondary)
        resp = self.client.get(reverse("ledger:commissionratio-current"))
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertIn("department_pct", resp.data)


class LedgerReportAPITests(LedgerFixtureMixin, APITestCase):
    def setUp(self):
        super().setUp()
        record_payment_confirmed(self.order, payment_ref="pay_1")

    def test_controller_report_has_totals(self):
        self.client.force_authenticate(self.primary)
        resp = self.client.get(reverse("ledger:ledgerentry-list"))
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data["count"], 1)
        self.assertEqual(Decimal(resp.data["totals"]["farmer"]), Decimal("360.00"))

    def test_customer_cannot_read_ledger(self):
        self.client.force_authenticate(self.customer)
        resp = self.client.get(reverse("ledger:ledgerentry-list"))
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_csv_export(self):
        self.client.force_authenticate(self.primary)
        resp = self.client.get(reverse("ledger:ledgerentry-export"))
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp["Content-Type"], "text/csv")
        self.assertIn("farmer_share", resp.content.decode())

    def test_payout_sheet_aggregates_farmer_share(self):
        self.client.force_authenticate(self.primary)
        resp = self.client.get(reverse("ledger:ledgerentry-payout"))
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(resp.data), 1)
        self.assertEqual(Decimal(resp.data[0]["total_owed"]), Decimal("360.00"))

    def test_verify_reports_valid_chain(self):
        self.client.force_authenticate(self.primary)
        resp = self.client.get(reverse("ledger:ledgerentry-verify"))
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertTrue(resp.data["valid"])
