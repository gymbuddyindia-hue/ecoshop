"""Deleting and editing, under the Primary Controller's say-so.

The rule the department settled on: taking something away or rewriting a record
needs the Primary Controller; moving the day's work forward does not. These
cover the taking-away half, plus the one thing that cannot be taken away at all
because the ledger depends on it.
"""

from __future__ import annotations

from decimal import Decimal

from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from apps.accounts.models import Role, User
from apps.catalogue.models import CatalogueItem, Section, Unit
from apps.listings.models import Listing, ListingStatus
from apps.orders.models import Address, Fulfilment, Order, OrderItem, PaymentMode

from .models import ApprovalAction, ApprovalRequest, ApprovalStatus


class EditFixture(APITestCase):
    def setUp(self):
        super().setUp()
        self.primary = User.objects.create_user(
            phone="9000000001", role=Role.PRIMARY_CONTROLLER, password="pass12",
            name="Officer",
        )
        self.secondary = User.objects.create_user(
            phone="9000000009", role=Role.SECONDARY_CONTROLLER, password="pass12",
            name="Assistant",
        )
        self.farmer = User.objects.create_user(
            phone="9000000002", role=Role.FARMER, password="pass12", name="Ravi",
            pickup_address="Farm road", pickup_pincode="676555",
        )
        self.customer = User.objects.create_customer(
            phone="9000000004", password="pass12", name="Asha"
        )
        self.unit = Unit.objects.create(name="Kg", created_by=self.primary)
        self.item = CatalogueItem.objects.create(
            section=Section.objects.get(slug="fruits-vegetables"),
            name_en="Tomato", name_ml="തക്കാളി",
            default_unit=self.unit, created_by=self.primary,
        )
        self.listing = Listing.objects.create(
            catalogue_item=self.item, seller=self.farmer, unit=self.unit,
            proposed_price=Decimal("30.00"), approved_price=Decimal("30.00"),
            stock_qty=Decimal("10"), status=ListingStatus.LIVE,
            allow_home_delivery=True,
        )

    def sell_it(self):
        """Put the listing into a real order, so it can no longer be deleted."""
        order = Order.objects.create(
            customer=self.customer, payment_mode=PaymentMode.COD_CASH,
            total=Decimal("30.00"),
        )
        fulfilment = Fulfilment.objects.create(order=order, seller=self.farmer)
        OrderItem.objects.create(
            fulfilment=fulfilment, listing=self.listing, qty=Decimal("1"),
            unit_price_at_purchase=Decimal("30.00"), line_total=Decimal("30.00"),
        )

    def allow(self, action):
        approval = ApprovalRequest.objects.get(action=action, status=ApprovalStatus.PENDING)
        self.client.force_authenticate(self.primary)
        return self.client.post(
            reverse("approvals:approvalrequest-approve", args=[approval.id]),
            {"note": ""}, format="json",
        )


class DeleteListingTests(EditFixture):
    """Farmers list things by mistake. Those can go; sold ones cannot."""

    def _delete(self):
        return self.client.delete(
            reverse("listings:listing-detail", args=[self.listing.id])
        )

    def test_the_primary_controller_deletes_an_unsold_listing(self):
        self.client.force_authenticate(self.primary)
        resp = self._delete()
        self.assertEqual(resp.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Listing.objects.filter(pk=self.listing.pk).exists())

    def test_a_secondary_controller_only_files_a_request(self):
        self.client.force_authenticate(self.secondary)
        resp = self._delete()
        self.assertEqual(resp.status_code, status.HTTP_202_ACCEPTED)
        self.assertTrue(Listing.objects.filter(pk=self.listing.pk).exists())

    def test_approving_the_request_deletes_it(self):
        self.client.force_authenticate(self.secondary)
        self._delete()
        self.allow(ApprovalAction.LISTING_DELETE)
        self.assertFalse(Listing.objects.filter(pk=self.listing.pk).exists())

    def test_a_sold_listing_cannot_be_deleted_by_anyone(self):
        """It is part of a real order and of the ledger. Deleting it would blow
        a hole in the history the ledger exists to protect."""
        self.sell_it()
        self.client.force_authenticate(self.primary)
        resp = self._delete()
        self.assertEqual(resp.status_code, status.HTTP_409_CONFLICT)
        self.assertTrue(Listing.objects.filter(pk=self.listing.pk).exists())

    def test_a_sold_listing_does_not_even_reach_the_approvals_queue(self):
        """No point asking the Primary Controller for something impossible."""
        self.sell_it()
        self.client.force_authenticate(self.secondary)
        self._delete()
        self.assertFalse(ApprovalRequest.objects.exists())

    def test_a_farmer_cannot_delete_their_own_listing(self):
        self.client.force_authenticate(self.farmer)
        resp = self._delete()
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_a_listing_sold_after_the_request_is_not_deleted(self):
        """Allowed, but the world moved. The request records why nothing went."""
        self.client.force_authenticate(self.secondary)
        self._delete()
        self.sell_it()

        resp = self.allow(ApprovalAction.LISTING_DELETE)
        self.assertEqual(resp.status_code, status.HTTP_409_CONFLICT)
        self.assertTrue(Listing.objects.filter(pk=self.listing.pk).exists())


class CatalogueEditTests(EditFixture):
    def _patch(self, **body):
        return self.client.patch(
            reverse("catalogue:catalogueitem-detail", args=[self.item.id]), body
        )

    def test_the_primary_controller_edits_it_straight_away(self):
        self.client.force_authenticate(self.primary)
        resp = self._patch(name_en="Tomatoes", name_ml="തക്കാളികൾ")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.item.refresh_from_db()
        self.assertEqual(self.item.name_en, "Tomatoes")

    def test_a_secondary_controller_only_files_a_request(self):
        self.client.force_authenticate(self.secondary)
        resp = self._patch(name_en="Tomatoes")
        self.assertEqual(resp.status_code, status.HTTP_202_ACCEPTED)
        self.item.refresh_from_db()
        self.assertEqual(self.item.name_en, "Tomato")

    def test_approving_it_applies_the_change(self):
        self.client.force_authenticate(self.secondary)
        self._patch(name_en="Tomatoes", name_ml="തക്കാളികൾ")
        self.allow(ApprovalAction.CATALOGUE_UPDATE)
        self.item.refresh_from_db()
        self.assertEqual(self.item.name_en, "Tomatoes")
        self.assertEqual(self.item.name_ml, "തക്കാളികൾ")

    def test_the_request_says_what_changes(self):
        self.client.force_authenticate(self.secondary)
        self._patch(name_en="Tomatoes")
        request = ApprovalRequest.objects.get(action=ApprovalAction.CATALOGUE_UPDATE)
        self.assertIn("Tomatoes", request.summary)


class CatalogueDeleteTests(EditFixture):
    def _delete(self):
        return self.client.delete(
            reverse("catalogue:catalogueitem-detail", args=[self.item.id])
        )

    def test_an_unused_item_is_deleted_outright(self):
        self.listing.delete()
        self.client.force_authenticate(self.primary)
        resp = self._delete()
        self.assertEqual(resp.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(CatalogueItem.objects.filter(pk=self.item.pk).exists())

    def test_an_item_that_has_been_listed_is_hidden_not_deleted(self):
        """Listings reference it and orders reference those listings, so
        removing it would erase what a past sale was for."""
        self.client.force_authenticate(self.primary)
        resp = self._delete()
        self.assertEqual(resp.status_code, status.HTTP_200_OK)

        self.item.refresh_from_db()
        self.assertFalse(self.item.is_active)
        self.assertTrue(CatalogueItem.objects.filter(pk=self.item.pk).exists())

    def test_a_secondary_controller_only_files_a_request(self):
        self.client.force_authenticate(self.secondary)
        resp = self._delete()
        self.assertEqual(resp.status_code, status.HTTP_202_ACCEPTED)
        self.item.refresh_from_db()
        self.assertTrue(self.item.is_active)

    def test_approving_it_hides_an_item_in_use(self):
        self.client.force_authenticate(self.secondary)
        self._delete()
        self.allow(ApprovalAction.CATALOGUE_DELETE)
        self.item.refresh_from_db()
        self.assertFalse(self.item.is_active)


class FarmerEditTests(EditFixture):
    def _patch(self, **body):
        return self.client.patch(reverse("farmer-detail", args=[self.farmer.id]), body)

    def test_the_primary_controller_corrects_a_name_straight_away(self):
        self.client.force_authenticate(self.primary)
        resp = self._patch(name="Ravi Kumar")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.farmer.refresh_from_db()
        self.assertEqual(self.farmer.name, "Ravi Kumar")

    def test_a_secondary_controller_only_files_a_request(self):
        self.client.force_authenticate(self.secondary)
        resp = self._patch(name="Ravi Kumar")
        self.assertEqual(resp.status_code, status.HTTP_202_ACCEPTED)
        self.farmer.refresh_from_db()
        self.assertEqual(self.farmer.name, "Ravi")

    def test_approving_it_applies_the_change(self):
        self.client.force_authenticate(self.secondary)
        self._patch(name="Ravi Kumar", pickup_address="New farm road")
        self.allow(ApprovalAction.FARMER_UPDATE)
        self.farmer.refresh_from_db()
        self.assertEqual(self.farmer.name, "Ravi Kumar")
        self.assertEqual(self.farmer.pickup_address, "New farm road")

    def test_changing_the_mobile_number_changes_their_login(self):
        self.client.force_authenticate(self.primary)
        resp = self._patch(phone="9000000077")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.farmer.refresh_from_db()
        self.assertEqual(self.farmer.phone, "9000000077")

    def test_the_warning_about_the_login_is_in_the_request(self):
        """The Primary Controller must not learn what this does afterwards."""
        self.client.force_authenticate(self.secondary)
        self._patch(phone="9000000077")
        request = ApprovalRequest.objects.get(action=ApprovalAction.FARMER_UPDATE)
        self.assertIn("login", request.summary)
        self.assertIn("signed out", request.summary)

    def test_a_number_already_in_use_is_refused(self):
        self.client.force_authenticate(self.primary)
        resp = self._patch(phone=self.customer.phone)
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.farmer.refresh_from_db()
        self.assertEqual(self.farmer.phone, "9000000002")

    def test_changing_nothing_needs_no_approval(self):
        self.client.force_authenticate(self.secondary)
        resp = self._patch(name=self.farmer.name)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertFalse(ApprovalRequest.objects.exists())

    def test_the_test_account_flag_stays_immediate(self):
        """It only decides whether an account's orders reach the money reports,
        it is reversible, and the office flips it while trying the app out."""
        self.client.force_authenticate(self.secondary)
        resp = self._patch(is_test_account=True)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.farmer.refresh_from_db()
        self.assertTrue(self.farmer.is_test_account)
        self.assertFalse(ApprovalRequest.objects.exists())

    def test_removing_a_farmer_is_still_its_own_decision(self):
        """Deactivating has its own action and its own warning; it must not be
        swallowed by the general edit path."""
        self.client.force_authenticate(self.secondary)
        self._patch(is_active=False)
        self.assertTrue(
            ApprovalRequest.objects.filter(
                action=ApprovalAction.FARMER_DEACTIVATE
            ).exists()
        )
