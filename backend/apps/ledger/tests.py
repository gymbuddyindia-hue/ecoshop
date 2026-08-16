"""Tests for the financial truth layer (blueprint §7, §8).

These cover the hard requirements: the ledger is append-only, tamper-evident via
a hash chain, and never editable; commission splits reconcile exactly to gross.
"""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from apps.accounts.models import Role, User
from apps.catalogue.models import CatalogueItem, Section, Unit
from apps.approvals.models import ApprovalAction, ApprovalRequest, ApprovalStatus
from apps.ledger.models import GENESIS_HASH, CommissionRatio, LedgerEntry, Payout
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
            allow_home_delivery=True,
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
        """With nothing paid out yet, everything earned is still outstanding.

        The sheet used to report a single "total_owed" taken from the ledger
        alone, which quietly assumed no farmer had ever been paid. It now
        reports what was earned, what has been handed over, and the difference.
        """
        self.client.force_authenticate(self.primary)
        resp = self.client.get(reverse("ledger:ledgerentry-payout"))
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(resp.data), 1)

        row = resp.data[0]
        self.assertEqual(Decimal(row["total_earned"]), Decimal("360.00"))
        self.assertEqual(Decimal(row["total_paid"]), Decimal("0.00"))
        self.assertEqual(Decimal(row["outstanding"]), Decimal("360.00"))

    def test_verify_reports_valid_chain(self):
        self.client.force_authenticate(self.primary)
        resp = self.client.get(reverse("ledger:ledgerentry-verify"))
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertTrue(resp.data["valid"])


class PayoutRecordTests(LedgerFixtureMixin, APITestCase):
    """What the department has actually handed over.

    The ledger says what a farmer earned. Until payments were recorded, the
    sheet showed the same total every month and the only record of a settlement
    was somebody remembering which dates they had already covered.
    """

    def setUp(self):
        super().setUp()
        record_payment_confirmed(self.order)
        self.client.force_authenticate(self.primary)
        self.today = timezone.localdate()

    def _sheet(self):
        resp = self.client.get(reverse("ledger:ledgerentry-payout"))
        return {row["seller"]: row for row in resp.data}

    def _pay(self, amount="100.00", **extra):
        body = {
            "seller": self.farmer.id,
            "amount": amount,
            "paid_on": str(self.today),
            "method": "cash",
        }
        body.update(extra)
        return self.client.post(reverse("ledger:payout-list"), body)

    def test_a_farmer_starts_owed_everything_they_earned(self):
        row = self._sheet()[self.farmer.id]
        self.assertEqual(Decimal(row["total_paid"]), Decimal("0.00"))
        self.assertEqual(row["outstanding"], row["total_earned"])

    def test_recording_a_payment_reduces_what_is_outstanding(self):
        earned = Decimal(self._sheet()[self.farmer.id]["total_earned"])
        resp = self._pay(amount="100.00")
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)

        row = self._sheet()[self.farmer.id]
        self.assertEqual(Decimal(row["total_paid"]), Decimal("100.00"))
        self.assertEqual(Decimal(row["outstanding"]), earned - Decimal("100.00"))

    def test_part_payments_add_up(self):
        self._pay(amount="100.00")
        self._pay(amount="50.00")
        row = self._sheet()[self.farmer.id]
        self.assertEqual(Decimal(row["total_paid"]), Decimal("150.00"))

    def test_the_sheet_ignores_the_date_filters(self):
        """The old bug: the office read a period total and thought it was the
        amount owed."""
        self._pay(amount="100.00")
        resp = self.client.get(
            reverse("ledger:ledgerentry-payout") + "?date_from=2020-01-01&date_to=2020-01-02"
        )
        row = next(r for r in resp.data if r["seller"] == self.farmer.id)
        self.assertEqual(Decimal(row["total_paid"]), Decimal("100.00"))
        self.assertGreater(Decimal(row["total_earned"]), Decimal("0.00"))

    def test_who_recorded_it_and_when_is_kept(self):
        self._pay(reference="Voucher 12", note="Handed over at the office")
        payout = Payout.objects.get(seller=self.farmer)
        self.assertEqual(payout.recorded_by, self.primary)
        self.assertEqual(payout.reference, "Voucher 12")
        self.assertEqual(payout.paid_on, self.today)

    def test_a_payment_cannot_be_dated_in_the_future(self):
        resp = self._pay(paid_on=str(self.today + timedelta(days=1)))
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_zero_and_negative_amounts_are_refused(self):
        self.assertEqual(self._pay(amount="0").status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(self._pay(amount="-5").status_code, status.HTTP_400_BAD_REQUEST)

    def test_only_farmers_are_paid_out(self):
        resp = self._pay(seller=self.customer.id)
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_a_farmer_cannot_record_their_own_payment(self):
        self.client.force_authenticate(self.farmer)
        resp = self._pay()
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_a_payment_record_cannot_be_edited(self):
        self._pay()
        payout = Payout.objects.get(seller=self.farmer)
        resp = self.client.patch(
            reverse("ledger:payout-list") + f"{payout.id}/", {"amount": "9999.00"}
        )
        self.assertIn(
            resp.status_code,
            {status.HTTP_404_NOT_FOUND, status.HTTP_405_METHOD_NOT_ALLOWED},
        )
        payout.refresh_from_db()
        self.assertEqual(payout.amount, Decimal("100.00"))


class PayoutCancellationTests(LedgerFixtureMixin, APITestCase):
    """Striking out a payment written down in error."""

    def setUp(self):
        super().setUp()
        record_payment_confirmed(self.order)
        self.secondary = User.objects.create_user(
            phone="9000000009", role=Role.SECONDARY_CONTROLLER, password="pw",
            name="Assistant",
        )
        self.payout = Payout.objects.create(
            seller=self.farmer, amount=Decimal("100.00"),
            paid_on=timezone.localdate(), method="cash", recorded_by=self.primary,
        )

    def _cancel(self, reason="Entered twice by mistake"):
        return self.client.post(
            reverse("ledger:payout-cancel", args=[self.payout.id]), {"reason": reason}
        )

    def test_the_primary_controller_cancels_it_and_the_money_is_owed_again(self):
        self.client.force_authenticate(self.primary)
        resp = self._cancel()
        self.assertEqual(resp.status_code, status.HTTP_200_OK)

        self.payout.refresh_from_db()
        self.assertTrue(self.payout.is_cancelled)
        sheet = self.client.get(reverse("ledger:ledgerentry-payout")).data
        row = next(r for r in sheet if r["seller"] == self.farmer.id)
        self.assertEqual(Decimal(row["total_paid"]), Decimal("0.00"))

    def test_the_record_is_kept_not_deleted(self):
        self.client.force_authenticate(self.primary)
        self._cancel(reason="Wrong farmer")
        self.payout.refresh_from_db()
        self.assertEqual(self.payout.cancel_reason, "Wrong farmer")
        self.assertEqual(self.payout.cancelled_by, self.primary)
        self.assertTrue(Payout.objects.filter(pk=self.payout.pk).exists())

    def test_a_secondary_controller_only_files_a_request(self):
        self.client.force_authenticate(self.secondary)
        resp = self._cancel()
        self.assertEqual(resp.status_code, status.HTTP_202_ACCEPTED)
        self.payout.refresh_from_db()
        self.assertFalse(self.payout.is_cancelled)

    def test_approving_the_request_cancels_it(self):
        self.client.force_authenticate(self.secondary)
        self._cancel()
        approval = ApprovalRequest.objects.get(
            action=ApprovalAction.PAYOUT_CANCEL, status=ApprovalStatus.PENDING
        )
        self.client.force_authenticate(self.primary)
        resp = self.client.post(
            reverse("approvals:approvalrequest-approve", args=[approval.id]),
            {"note": ""},
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.payout.refresh_from_db()
        self.assertTrue(self.payout.is_cancelled)

    def test_a_reason_is_required(self):
        self.client.force_authenticate(self.primary)
        resp = self._cancel(reason="   ")
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_cancelling_twice_is_refused(self):
        self.client.force_authenticate(self.primary)
        self._cancel()
        resp = self._cancel()
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
