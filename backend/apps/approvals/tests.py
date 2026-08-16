"""The Primary Controller's say-so, end to end.

Each guarded action is checked twice: the Primary Controller doing it straight
away, and a secondary controller's click turning into a request that changes
nothing until it is allowed.
"""

from __future__ import annotations

from decimal import Decimal

from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from apps.accounts.models import Role, User
from apps.catalogue.models import CatalogueItem, Section, Unit
from apps.listings.models import Listing, ListingStatus
from apps.notifications.models import Notification, NotificationKind
from apps.orders.models import (
    Address,
    DeliveryDistanceBand,
    DeliveryStatus,
    Order,
    PaymentMode,
    ServiceableArea,
)

from .models import ApprovalAction, ApprovalRequest, ApprovalStatus


class ApprovalFixtureMixin:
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
            phone="9000000002", role=Role.FARMER, password="pass12", name="Ravi"
        )
        self.customer = User.objects.create_customer(
            phone="9000000004", password="pass12", name="Asha"
        )

        self.unit = Unit.objects.create(name="Kg", created_by=self.primary)
        self.item = CatalogueItem.objects.create(
            section=Section.objects.get(slug="fruits-vegetables"),
            name_en="Potato", name_ml="ഉരുളക്കിഴങ്ങ്",
            default_unit=self.unit, created_by=self.primary,
        )
        self.listing = Listing.objects.create(
            catalogue_item=self.item, seller=self.farmer, unit=self.unit,
            proposed_price=Decimal("40.00"), approved_price=Decimal("40.00"),
            stock_qty=Decimal("100"), status=ListingStatus.LIVE,
            allow_home_delivery=True,
        )
        self.area = ServiceableArea.objects.get_or_create(
            pincode="676301", defaults={"place_name": "Makkaraparamba", "is_active": True}
        )[0]
        self.address = Address.objects.create(
            customer=self.customer, label="Home", line="House 1",
            pincode="676301", phone="9000000004",
        )

    def place_order(self) -> Order:
        self.client.force_authenticate(self.customer)
        resp = self.client.post(
            reverse("orders:order-list"),
            {
                "address": self.address.id,
                "payment_mode": PaymentMode.COD_CASH,
                "items": [{"listing": self.listing.id, "qty": "2"}],
            },
            format="json",
        )
        return Order.objects.get(pk=resp.data["id"])

    def pending(self, action: str) -> ApprovalRequest:
        return ApprovalRequest.objects.get(action=action, status=ApprovalStatus.PENDING)

    def approve(self, approval: ApprovalRequest, note: str = ""):
        self.client.force_authenticate(self.primary)
        return self.client.post(
            reverse("approvals:approvalrequest-approve", args=[approval.id]),
            {"note": note},
            format="json",
        )


class VoidOrderApprovalTests(ApprovalFixtureMixin, APITestCase):
    def setUp(self):
        super().setUp()
        self.order = self.place_order()

    def _void(self, reason="Customer denies placing it"):
        return self.client.post(
            reverse("orders:order-void", args=[self.order.id]), {"reason": reason}
        )

    def test_primary_controller_voids_straight_away(self):
        self.client.force_authenticate(self.primary)
        resp = self._void()
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.order.refresh_from_db()
        self.assertTrue(self.order.is_void)

    def test_primary_controller_leaves_a_record_of_having_done_it(self):
        self.client.force_authenticate(self.primary)
        self._void()
        record = ApprovalRequest.objects.get(action=ApprovalAction.ORDER_VOID)
        self.assertEqual(record.status, ApprovalStatus.APPROVED)
        self.assertEqual(record.decided_by, self.primary)

    def test_secondary_controller_only_files_a_request(self):
        self.client.force_authenticate(self.secondary)
        resp = self._void()
        self.assertEqual(resp.status_code, status.HTTP_202_ACCEPTED)
        self.order.refresh_from_db()
        self.assertFalse(self.order.is_void)
        self.assertEqual(resp.data["approval_request"]["status"], ApprovalStatus.PENDING)

    def test_approving_the_request_voids_the_order(self):
        self.client.force_authenticate(self.secondary)
        self._void(reason="Duplicate of order 12")
        approval = self.pending(ApprovalAction.ORDER_VOID)

        resp = self.approve(approval)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.order.refresh_from_db()
        self.assertTrue(self.order.is_void)
        self.assertEqual(self.order.void_reason, "Duplicate of order 12")
        self.assertEqual(self.order.voided_by, self.primary)

    def test_refusing_the_request_changes_nothing(self):
        self.client.force_authenticate(self.secondary)
        self._void()
        approval = self.pending(ApprovalAction.ORDER_VOID)

        self.client.force_authenticate(self.primary)
        resp = self.client.post(
            reverse("approvals:approvalrequest-reject", args=[approval.id]),
            {"note": "Order was genuine"},
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.order.refresh_from_db()
        self.assertFalse(self.order.is_void)
        approval.refresh_from_db()
        self.assertEqual(approval.status, ApprovalStatus.REJECTED)

    def test_a_secondary_controller_cannot_approve(self):
        self.client.force_authenticate(self.secondary)
        self._void()
        approval = self.pending(ApprovalAction.ORDER_VOID)
        resp = self.client.post(
            reverse("approvals:approvalrequest-approve", args=[approval.id])
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.order.refresh_from_db()
        self.assertFalse(self.order.is_void)

    def test_two_controllers_asking_twice_make_one_request(self):
        self.client.force_authenticate(self.secondary)
        self._void()
        self._void()
        self.assertEqual(
            ApprovalRequest.objects.filter(
                action=ApprovalAction.ORDER_VOID, status=ApprovalStatus.PENDING
            ).count(),
            1,
        )

    def test_a_request_can_be_withdrawn_by_the_one_who_made_it(self):
        self.client.force_authenticate(self.secondary)
        self._void()
        approval = self.pending(ApprovalAction.ORDER_VOID)
        resp = self.client.post(
            reverse("approvals:approvalrequest-withdraw", args=[approval.id])
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        approval.refresh_from_db()
        self.assertEqual(approval.status, ApprovalStatus.WITHDRAWN)

    def test_deciding_twice_is_refused(self):
        self.client.force_authenticate(self.secondary)
        self._void()
        approval = self.pending(ApprovalAction.ORDER_VOID)
        self.approve(approval)
        resp = self.approve(approval)
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_an_approval_that_can_no_longer_be_applied_says_so(self):
        """The order was written off by hand while the request was waiting."""
        self.client.force_authenticate(self.secondary)
        self._void()
        approval = self.pending(ApprovalAction.ORDER_VOID)

        self.client.force_authenticate(self.primary)
        self._void(reason="Handled on the phone")

        resp = self.approve(approval)
        self.assertEqual(resp.status_code, status.HTTP_409_CONFLICT)
        approval.refresh_from_db()
        self.assertEqual(approval.status, ApprovalStatus.APPROVED)
        self.assertTrue(approval.apply_error)


class UndoDeliveryTests(ApprovalFixtureMixin, APITestCase):
    def setUp(self):
        super().setUp()
        self.order = self.place_order()
        self.client.force_authenticate(self.primary)
        self.client.post(reverse("orders:order-approve", args=[self.order.id]))
        self.fulfilment = self.order.fulfilments.first()
        self.client.patch(
            reverse("orders:fulfilment-detail", args=[self.fulfilment.id]),
            {"delivery_status": DeliveryStatus.DELIVERED},
        )
        self.fulfilment.refresh_from_db()

    def _undo(self, reason="Marked delivered by mistake"):
        return self.client.post(
            reverse("orders:fulfilment-undo-delivery", args=[self.fulfilment.id]),
            {"reason": reason},
        )

    def test_primary_controller_undoes_it_straight_away(self):
        resp = self._undo()
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.fulfilment.refresh_from_db()
        self.assertEqual(self.fulfilment.delivery_status, DeliveryStatus.PENDING)

    def test_the_stock_is_left_alone(self):
        """The produce is still spoken for by this order, which is live again."""
        self.listing.refresh_from_db()
        before = self.listing.stock_qty
        self._undo()
        self.listing.refresh_from_db()
        self.assertEqual(self.listing.stock_qty, before)

    def test_a_reason_is_required(self):
        resp = self._undo(reason="  ")
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.fulfilment.refresh_from_db()
        self.assertEqual(self.fulfilment.delivery_status, DeliveryStatus.DELIVERED)

    def test_secondary_controller_only_files_a_request(self):
        self.client.force_authenticate(self.secondary)
        resp = self._undo()
        self.assertEqual(resp.status_code, status.HTTP_202_ACCEPTED)
        self.fulfilment.refresh_from_db()
        self.assertEqual(self.fulfilment.delivery_status, DeliveryStatus.DELIVERED)

    def test_approving_it_puts_the_delivery_back_to_pending(self):
        self.client.force_authenticate(self.secondary)
        self._undo()
        self.approve(self.pending(ApprovalAction.ORDER_UNDO_DELIVERY))
        self.fulfilment.refresh_from_db()
        self.assertEqual(self.fulfilment.delivery_status, DeliveryStatus.PENDING)

    def test_a_farmer_cannot_undo_their_own_delivery(self):
        self.client.force_authenticate(self.farmer)
        resp = self._undo()
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_a_farmer_cannot_reach_around_it_with_the_status_field(self):
        """Otherwise the ordinary status dropdown would be a way past approval."""
        self.client.force_authenticate(self.farmer)
        resp = self.client.patch(
            reverse("orders:fulfilment-detail", args=[self.fulfilment.id]),
            {"delivery_status": DeliveryStatus.PENDING},
        )
        self.assertEqual(resp.status_code, status.HTTP_409_CONFLICT)
        self.fulfilment.refresh_from_db()
        self.assertEqual(self.fulfilment.delivery_status, DeliveryStatus.DELIVERED)

    def test_a_secondary_controller_cannot_either(self):
        self.client.force_authenticate(self.secondary)
        resp = self.client.patch(
            reverse("orders:fulfilment-detail", args=[self.fulfilment.id]),
            {"delivery_status": DeliveryStatus.PENDING},
        )
        self.assertEqual(resp.status_code, status.HTTP_409_CONFLICT)

    def test_an_order_can_be_voided_after_the_delivery_is_undone(self):
        """The whole point: a delivery that never happened, then a write-off,
        and the produce goes back on sale because it never left the farmer."""
        self._undo()
        self.listing.refresh_from_db()
        before = self.listing.stock_qty

        resp = self.client.post(
            reverse("orders:order-void", args=[self.order.id]),
            {"reason": "Never delivered, customer had moved"},
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.listing.refresh_from_db()
        self.assertEqual(self.listing.stock_qty, before + Decimal("2"))


class FarmerRemovalTests(ApprovalFixtureMixin, APITestCase):
    def _remove(self):
        return self.client.patch(
            reverse("farmer-detail", args=[self.farmer.id]), {"is_active": False}
        )

    def test_primary_controller_removes_straight_away(self):
        self.client.force_authenticate(self.primary)
        resp = self._remove()
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.farmer.refresh_from_db()
        self.assertFalse(self.farmer.is_active)

    def test_secondary_controller_only_files_a_request(self):
        self.client.force_authenticate(self.secondary)
        resp = self._remove()
        self.assertEqual(resp.status_code, status.HTTP_202_ACCEPTED)
        self.farmer.refresh_from_db()
        self.assertTrue(self.farmer.is_active)

    def test_approving_it_removes_the_farmer(self):
        self.client.force_authenticate(self.secondary)
        self._remove()
        self.approve(self.pending(ApprovalAction.FARMER_DEACTIVATE))
        self.farmer.refresh_from_db()
        self.assertFalse(self.farmer.is_active)

    def test_removing_a_farmer_takes_their_produce_off_sale(self):
        """Otherwise a customer buys from someone who cannot sign in to see the
        order, let alone deliver it."""
        self.client.force_authenticate(self.primary)
        self._remove()
        self.listing.refresh_from_db()
        self.assertEqual(self.listing.status, ListingStatus.PULLED)
        self.assertIn("removed", self.listing.pull_reason)

    def test_the_produce_stays_on_sale_until_the_removal_is_allowed(self):
        self.client.force_authenticate(self.secondary)
        self._remove()
        self.listing.refresh_from_db()
        self.assertEqual(self.listing.status, ListingStatus.LIVE)

        self.approve(self.pending(ApprovalAction.FARMER_DEACTIVATE))
        self.listing.refresh_from_db()
        self.assertEqual(self.listing.status, ListingStatus.PULLED)

    def test_a_removed_farmers_produce_is_not_in_the_shop(self):
        self.client.force_authenticate(self.primary)
        self._remove()
        self.client.force_authenticate(self.customer)
        resp = self.client.get(reverse("listings:listing-list") + "?shop=1")
        ids = [row["id"] for row in resp.data["results"]]
        self.assertNotIn(self.listing.id, ids)

    def test_putting_a_farmer_back_needs_no_approval(self):
        self.farmer.is_active = False
        self.farmer.save(update_fields=["is_active"])
        self.client.force_authenticate(self.secondary)
        resp = self.client.patch(
            reverse("farmer-detail", args=[self.farmer.id]), {"is_active": True}
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.farmer.refresh_from_db()
        self.assertTrue(self.farmer.is_active)

    def test_correcting_a_name_now_needs_approval_too(self):
        """A farmer's name is on every order they have ever sold, so the office
        asked for the same guard as the rest of their details."""
        self.client.force_authenticate(self.secondary)
        resp = self.client.patch(
            reverse("farmer-detail", args=[self.farmer.id]), {"name": "Ravi Kumar"}
        )
        self.assertEqual(resp.status_code, status.HTTP_202_ACCEPTED)
        self.farmer.refresh_from_db()
        self.assertEqual(self.farmer.name, "Ravi")
        self.assertTrue(
            ApprovalRequest.objects.filter(
                action=ApprovalAction.FARMER_UPDATE
            ).exists()
        )

    def test_a_change_that_changes_nothing_needs_no_approval(self):
        """Saving a form without touching it should not queue a decision."""
        self.client.force_authenticate(self.secondary)
        resp = self.client.patch(
            reverse("farmer-detail", args=[self.farmer.id]), {"name": self.farmer.name}
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertFalse(ApprovalRequest.objects.exists())


class PincodeApprovalTests(ApprovalFixtureMixin, APITestCase):
    def test_removing_a_pincode_needs_the_primary_controller(self):
        self.client.force_authenticate(self.secondary)
        resp = self.client.delete(
            reverse("orders:serviceablearea-detail", args=[self.area.id])
        )
        self.assertEqual(resp.status_code, status.HTTP_202_ACCEPTED)
        self.assertTrue(ServiceableArea.objects.filter(pk=self.area.pk).exists())

        self.approve(self.pending(ApprovalAction.AREA_DELETE))
        self.assertFalse(ServiceableArea.objects.filter(pk=self.area.pk).exists())

    def test_the_primary_controller_removes_it_straight_away(self):
        self.client.force_authenticate(self.primary)
        resp = self.client.delete(
            reverse("orders:serviceablearea-detail", args=[self.area.id])
        )
        self.assertEqual(resp.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(ServiceableArea.objects.filter(pk=self.area.pk).exists())

    def test_changing_the_charges_needs_the_primary_controller(self):
        self.client.force_authenticate(self.secondary)
        resp = self.client.patch(
            reverse("orders:serviceablearea-detail", args=[self.area.id]),
            {"delivery_charge": "30.00", "minimum_order_value": "300.00"},
        )
        self.assertEqual(resp.status_code, status.HTTP_202_ACCEPTED)
        self.area.refresh_from_db()
        self.assertEqual(self.area.delivery_charge, Decimal("0.00"))

        self.approve(self.pending(ApprovalAction.AREA_CHARGES))
        self.area.refresh_from_db()
        self.assertEqual(self.area.delivery_charge, Decimal("30.00"))
        self.assertEqual(self.area.minimum_order_value, Decimal("300.00"))

    def test_the_coordinates_saved_alongside_the_charges_are_not_lost(self):
        """The delivery-terms form saves charges and location together, so a
        request that only carried the charges would quietly undo the rest."""
        self.client.force_authenticate(self.secondary)
        self.client.patch(
            reverse("orders:serviceablearea-detail", args=[self.area.id]),
            {
                "delivery_charge": "30.00",
                "minimum_order_value": "300.00",
                "latitude": "11.072100",
                "longitude": "76.085400",
            },
        )
        self.approve(self.pending(ApprovalAction.AREA_CHARGES))
        self.area.refresh_from_db()
        self.assertEqual(self.area.delivery_charge, Decimal("30.00"))
        self.assertEqual(self.area.latitude, Decimal("11.072100"))
        self.assertEqual(self.area.longitude, Decimal("76.085400"))

    def test_clearing_the_coordinates_survives_the_wait(self):
        self.area.latitude = Decimal("11.072100")
        self.area.longitude = Decimal("76.085400")
        self.area.save(update_fields=["latitude", "longitude"])

        self.client.force_authenticate(self.secondary)
        self.client.patch(
            reverse("orders:serviceablearea-detail", args=[self.area.id]),
            {"delivery_charge": "30.00", "latitude": None, "longitude": None},
            format="json",
        )
        self.approve(self.pending(ApprovalAction.AREA_CHARGES))
        self.area.refresh_from_db()
        self.assertIsNone(self.area.latitude)
        self.assertIsNone(self.area.longitude)

    def test_renaming_a_pincode_needs_no_approval(self):
        self.client.force_authenticate(self.secondary)
        resp = self.client.patch(
            reverse("orders:serviceablearea-detail", args=[self.area.id]),
            {"place_name": "Makkaraparamba town"},
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.area.refresh_from_db()
        self.assertEqual(self.area.place_name, "Makkaraparamba town")
        self.assertFalse(ApprovalRequest.objects.exists())

    def test_adding_a_pincode_needs_no_approval(self):
        self.client.force_authenticate(self.secondary)
        resp = self.client.post(
            reverse("orders:serviceablearea-list"),
            {"pincode": "676999", "place_name": "Vadakkangara"},
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertFalse(ApprovalRequest.objects.exists())


class DistanceChargeApprovalTests(ApprovalFixtureMixin, APITestCase):
    def setUp(self):
        super().setUp()
        self.band = DeliveryDistanceBand.objects.create(
            from_km=Decimal("0"), to_km=Decimal("5"),
            minimum_order_value=Decimal("200.00"), delivery_charge=Decimal("20.00"),
        )

    def test_adding_a_charge_needs_the_primary_controller(self):
        self.client.force_authenticate(self.secondary)
        resp = self.client.post(
            reverse("orders:distanceband-list"),
            {
                "from_km": "5", "to_km": "15",
                "minimum_order_value": "300.00", "delivery_charge": "40.00",
                "is_active": True,
            },
        )
        self.assertEqual(resp.status_code, status.HTTP_202_ACCEPTED)
        self.assertEqual(DeliveryDistanceBand.objects.count(), 1)

        self.approve(self.pending(ApprovalAction.BAND_CREATE))
        self.assertEqual(DeliveryDistanceBand.objects.count(), 2)
        added = DeliveryDistanceBand.objects.get(from_km=Decimal("5"))
        self.assertEqual(added.delivery_charge, Decimal("40.00"))

    def test_changing_a_charge_needs_the_primary_controller(self):
        self.client.force_authenticate(self.secondary)
        resp = self.client.patch(
            reverse("orders:distanceband-detail", args=[self.band.id]),
            {"delivery_charge": "35.00"},
        )
        self.assertEqual(resp.status_code, status.HTTP_202_ACCEPTED)
        self.band.refresh_from_db()
        self.assertEqual(self.band.delivery_charge, Decimal("20.00"))

        self.approve(self.pending(ApprovalAction.BAND_UPDATE))
        self.band.refresh_from_db()
        self.assertEqual(self.band.delivery_charge, Decimal("35.00"))

    def test_removing_a_charge_needs_the_primary_controller(self):
        self.client.force_authenticate(self.secondary)
        resp = self.client.delete(
            reverse("orders:distanceband-detail", args=[self.band.id])
        )
        self.assertEqual(resp.status_code, status.HTTP_202_ACCEPTED)
        self.assertTrue(DeliveryDistanceBand.objects.filter(pk=self.band.pk).exists())

        self.approve(self.pending(ApprovalAction.BAND_DELETE))
        self.assertFalse(DeliveryDistanceBand.objects.filter(pk=self.band.pk).exists())

    def test_the_primary_controller_changes_it_straight_away(self):
        self.client.force_authenticate(self.primary)
        resp = self.client.patch(
            reverse("orders:distanceband-detail", args=[self.band.id]),
            {"delivery_charge": "35.00"},
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.band.refresh_from_db()
        self.assertEqual(self.band.delivery_charge, Decimal("35.00"))


class ApprovalListTests(ApprovalFixtureMixin, APITestCase):
    def setUp(self):
        super().setUp()
        self.order = self.place_order()
        self.client.force_authenticate(self.secondary)
        self.client.post(
            reverse("orders:order-void", args=[self.order.id]), {"reason": "Prank"}
        )

    @staticmethod
    def _rows(resp):
        """The list, whether or not the API is paginated."""
        return resp.data["results"] if isinstance(resp.data, dict) else resp.data

    def test_both_controllers_can_see_the_queue(self):
        for who in (self.secondary, self.primary):
            self.client.force_authenticate(who)
            resp = self.client.get(reverse("approvals:approvalrequest-list"))
            self.assertEqual(resp.status_code, status.HTTP_200_OK)
            self.assertEqual(len(self._rows(resp)), 1)

    def test_a_farmer_cannot_see_the_queue(self):
        self.client.force_authenticate(self.farmer)
        resp = self.client.get(reverse("approvals:approvalrequest-list"))
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_the_pending_count_is_what_the_badge_reads(self):
        self.client.force_authenticate(self.primary)
        resp = self.client.get(reverse("approvals:approvalrequest-pending-count"))
        self.assertEqual(resp.data["pending"], 1)

    def test_the_summary_says_what_will_happen(self):
        self.client.force_authenticate(self.primary)
        resp = self.client.get(reverse("approvals:approvalrequest-list"))
        self.assertIn(f"order #{self.order.id}", self._rows(resp)[0]["summary"])


class ApprovalNotificationTests(ApprovalFixtureMixin, APITestCase):
    """Being told. A request nobody hears about is a correction that never
    happens, and the Primary Controller is the only one who can act on it.

    captureOnCommitCallbacks because the fan-out deliberately waits for the
    commit: nobody is told about a request that rolled back.
    """

    def _ask(self, who):
        order = self.place_order()
        self.client.force_authenticate(who)
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(
                reverse("orders:order-void", args=[order.id]),
                {"reason": "Customer denies placing it"},
            )
        return order

    @staticmethod
    def _notes(recipient=None):
        qs = Notification.objects.filter(kind=NotificationKind.APPROVAL_REQUESTED)
        return qs.filter(recipient=recipient) if recipient else qs

    def test_the_primary_controller_is_told(self):
        order = self._ask(self.secondary)
        note = self._notes(self.primary).first()
        self.assertIsNotNone(note)
        self.assertIn("Assistant", note.body)
        self.assertIn(f"order #{order.id}", note.body)

    def test_the_requester_is_not_told_about_their_own_request(self):
        self._ask(self.secondary)
        self.assertFalse(self._notes(self.secondary).exists())

    def test_the_primary_controller_acting_alone_tells_nobody(self):
        self._ask(self.primary)
        self.assertFalse(self._notes().exists())
