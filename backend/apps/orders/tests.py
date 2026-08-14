"""Orders API tests: checkout split, stock, and the §3 / §6 rules."""

from __future__ import annotations

from decimal import Decimal

from django.test import override_settings
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from apps.accounts.models import Role, User
from apps.catalogue.models import CatalogueItem, Section, Unit
from apps.listings.models import Listing, ListingStatus

from .models import (
    Address,
    DeliveryStatus,
    Order,
    OrderItem,
    PaymentMode,
    ServiceableArea,
)


class OrderFixtureMixin:
    def setUp(self):
        super().setUp()
        self.primary = User.objects.create_user(
            phone="9000000001", role=Role.PRIMARY_CONTROLLER, password="pass12"
        )
        self.farmer_a = User.objects.create_user(
            phone="9000000002", role=Role.FARMER, password="pass12", name="Ravi"
        )
        self.farmer_b = User.objects.create_user(
            phone="9000000003", role=Role.FARMER, password="pass12", name="Suma"
        )
        self.customer = User.objects.create_customer(
            phone="9000000004", password="pass12", name="Asha"
        )
        self.other_customer = User.objects.create_customer(
            phone="9000000005", password="pass12"
        )

        veg = Section.objects.get(slug="fruits-vegetables")
        self.unit = Unit.objects.create(name="Kg", created_by=self.primary)
        self.potato = CatalogueItem.objects.create(
            section=veg, name_en="Potato", name_ml="ഉരുളക്കിഴങ്ങ്",
            default_unit=self.unit, created_by=self.primary,
        )
        self.tomato = CatalogueItem.objects.create(
            section=veg, name_en="Tomato", name_ml="തക്കാളി",
            default_unit=self.unit, created_by=self.primary,
        )
        self.listing_a = self._listing(self.farmer_a, self.potato, price="40.00", stock="100")
        self.listing_b = self._listing(self.farmer_b, self.tomato, price="30.00", stock="10")
        self.address = Address.objects.create(
            customer=self.customer, label="Home", line="House 1", pincode="676301", phone="9000000004"
        )

    def _listing(self, seller, item, price, stock, status_=ListingStatus.LIVE):
        return Listing.objects.create(
            catalogue_item=item, seller=seller, unit=self.unit,
            proposed_price=Decimal(price), approved_price=Decimal(price),
            stock_qty=Decimal(stock), status=status_,
        )

    def checkout_payload(self, items=None, mode=PaymentMode.COD_CASH):
        return {
            "address": self.address.id,
            "payment_mode": mode,
            "items": items or [
                {"listing": self.listing_a.id, "qty": "2"},
                {"listing": self.listing_b.id, "qty": "3"},
            ],
        }


class DepartmentUpiTests(OrderFixtureMixin, APITestCase):
    """Department UPI setting: controllers set it, any signed-in user reads it
    (the farmer app renders it as the QR shown at COD-UPI deliveries)."""

    def test_controller_sets_and_farmer_reads(self):
        self.client.force_authenticate(self.primary)
        resp = self.client.put(
            reverse("orders:department-upi"),
            {"vpa": "makkaraparamba@sbi", "payee_name": "Makkaraparamba Agri Office"},
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)

        self.client.force_authenticate(self.farmer_a)
        resp = self.client.get(reverse("orders:department-upi"))
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data["vpa"], "makkaraparamba@sbi")

    def test_farmer_cannot_set(self):
        self.client.force_authenticate(self.farmer_a)
        resp = self.client.put(
            reverse("orders:department-upi"), {"vpa": "evil@upi"}, format="json"
        )
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_unset_returns_blank(self):
        self.client.force_authenticate(self.customer)
        resp = self.client.get(reverse("orders:department-upi"))
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data["vpa"], "")


class PrepaidRolloutTests(OrderFixtureMixin, APITestCase):
    """Prepaid checkout stays off until Razorpay is live (PREPAID_ENABLED)."""

    def test_prepaid_rejected_while_disabled(self):
        self.client.force_authenticate(self.customer)
        payload = self.checkout_payload(mode=PaymentMode.PREPAID)
        resp = self.client.post(reverse("orders:order-list"), payload, format="json")
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Order.objects.count(), 0)

    @override_settings(PREPAID_ENABLED=True)
    def test_prepaid_accepted_once_enabled(self):
        self.client.force_authenticate(self.customer)
        payload = self.checkout_payload(mode=PaymentMode.PREPAID)
        resp = self.client.post(reverse("orders:order-list"), payload, format="json")
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)

    def test_cod_modes_unaffected(self):
        self.client.force_authenticate(self.customer)
        for mode in (PaymentMode.COD_CASH, PaymentMode.COD_UPI):
            resp = self.client.post(
                reverse("orders:order-list"), self.checkout_payload(mode=mode), format="json"
            )
            self.assertEqual(resp.status_code, status.HTTP_201_CREATED, mode)


class CheckoutTests(OrderFixtureMixin, APITestCase):
    def test_checkout_splits_per_seller(self):
        self.client.force_authenticate(self.customer)
        resp = self.client.post(reverse("orders:order-list"), self.checkout_payload(), format="json")
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        # 2 sellers -> 2 fulfilments.
        self.assertEqual(len(resp.data["fulfilments"]), 2)
        # Total = 2*40 + 3*30 = 170.
        self.assertEqual(Decimal(resp.data["total"]), Decimal("170.00"))

    def test_checkout_decrements_stock(self):
        self.client.force_authenticate(self.customer)
        self.client.post(reverse("orders:order-list"), self.checkout_payload(), format="json")
        self.listing_a.refresh_from_db()
        self.listing_b.refresh_from_db()
        self.assertEqual(self.listing_a.stock_qty, Decimal("98"))
        self.assertEqual(self.listing_b.stock_qty, Decimal("7"))

    def test_buying_all_stock_marks_out_of_stock(self):
        self.client.force_authenticate(self.customer)
        payload = self.checkout_payload(items=[{"listing": self.listing_b.id, "qty": "10"}])
        self.client.post(reverse("orders:order-list"), payload, format="json")
        self.listing_b.refresh_from_db()
        self.assertEqual(self.listing_b.status, ListingStatus.OUT_OF_STOCK)

    def test_insufficient_stock_rolls_back(self):
        self.client.force_authenticate(self.customer)
        payload = self.checkout_payload(items=[{"listing": self.listing_b.id, "qty": "999"}])
        resp = self.client.post(reverse("orders:order-list"), payload, format="json")
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Order.objects.count(), 0)
        self.listing_b.refresh_from_db()
        self.assertEqual(self.listing_b.stock_qty, Decimal("10"))

    def test_non_live_listing_rejected(self):
        self.listing_a.status = ListingStatus.PENDING
        self.listing_a.save()
        self.client.force_authenticate(self.customer)
        resp = self.client.post(reverse("orders:order-list"), self.checkout_payload(), format="json")
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Order.objects.count(), 0)

    def test_duplicate_lines_merged(self):
        self.client.force_authenticate(self.customer)
        payload = self.checkout_payload(items=[
            {"listing": self.listing_a.id, "qty": "2"},
            {"listing": self.listing_a.id, "qty": "3"},
        ])
        self.client.post(reverse("orders:order-list"), payload, format="json")
        self.listing_a.refresh_from_db()
        self.assertEqual(self.listing_a.stock_qty, Decimal("95"))  # 100 - 5
        self.assertEqual(OrderItem.objects.filter(listing=self.listing_a).count(), 1)

    def test_empty_cart_rejected(self):
        self.client.force_authenticate(self.customer)
        payload = {"address": self.address.id, "payment_mode": PaymentMode.COD_CASH, "items": []}
        resp = self.client.post(reverse("orders:order-list"), payload, format="json")
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_foreign_address_rejected(self):
        foreign = Address.objects.create(
            customer=self.other_customer, line="x", pincode="676301", phone="9"
        )
        self.client.force_authenticate(self.customer)
        payload = self.checkout_payload()
        payload["address"] = foreign.id
        resp = self.client.post(reverse("orders:order-list"), payload, format="json")
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_farmer_cannot_checkout(self):
        self.client.force_authenticate(self.farmer_a)
        resp = self.client.post(reverse("orders:order-list"), self.checkout_payload(), format="json")
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)


class OrderVisibilityTests(OrderFixtureMixin, APITestCase):
    def _place_order(self):
        self.client.force_authenticate(self.customer)
        self.client.post(reverse("orders:order-list"), self.checkout_payload(), format="json")
        return Order.objects.get()

    def test_customer_sees_only_own_orders(self):
        self._place_order()
        self.client.force_authenticate(self.other_customer)
        resp = self.client.get(reverse("orders:order-list"))
        self.assertEqual(len(resp.data["results"]), 0)

    def test_controller_sees_all_orders(self):
        self._place_order()
        self.client.force_authenticate(self.primary)
        resp = self.client.get(reverse("orders:order-list"))
        self.assertEqual(len(resp.data["results"]), 1)

    def test_controller_order_list_carries_who_to_contact(self):
        """The dashboard order list has to name the customer and give the office
        a number to ring; an id alone is no use at the counter."""
        self._place_order()
        self.client.force_authenticate(self.primary)
        order = self.client.get(reverse("orders:order-list")).data["results"][0]
        self.assertEqual(order["customer_name"], "Asha")
        self.assertEqual(order["customer_phone"], "9000000004")
        self.assertEqual(order["address_detail"]["line"], "House 1")

    def test_controller_sees_each_sellers_slice_of_an_order(self):
        """One order split across two farmers must show both slices, so the
        office can see who owes which delivery."""
        self._place_order()
        self.client.force_authenticate(self.primary)
        order = self.client.get(reverse("orders:order-list")).data["results"][0]
        sellers = sorted(f["seller_name"] for f in order["fulfilments"])
        self.assertEqual(sellers, ["Ravi", "Suma"])

    def test_farmer_does_not_see_the_order_list(self):
        """Farmers get their own slices from /fulfilments/, never the full orders
        endpoint, which would expose other sellers' business."""
        self._place_order()
        self.client.force_authenticate(self.farmer_a)
        resp = self.client.get(reverse("orders:order-list"))
        self.assertEqual(len(resp.data["results"]), 0)


class AddressBookTests(OrderFixtureMixin, APITestCase):
    """A customer keeps several delivery addresses and picks one per order. One
    is the default, so checkout opens on the right one without them choosing."""

    def setUp(self):
        super().setUp()
        self.client.force_authenticate(self.customer)

    def _add(self, label="Work", pincode="676301"):
        return self.client.post(
            reverse("orders:address-list"),
            {"label": label, "line": f"{label} building", "pincode": pincode, "phone": "9000000004"},
        )

    def test_first_address_becomes_the_default(self):
        """self.address from the fixture predates the flag, so start clean."""
        Address.objects.filter(customer=self.customer).delete()
        resp = self._add(label="Home")
        self.assertTrue(resp.data["is_default"])

    def test_later_addresses_do_not_steal_the_default(self):
        Address.objects.filter(customer=self.customer).delete()
        self._add(label="Home")
        second = self._add(label="Work")
        self.assertFalse(second.data["is_default"])

    def test_customer_can_change_the_default(self):
        Address.objects.filter(customer=self.customer).delete()
        home = self._add(label="Home").data
        work = self._add(label="Work").data
        resp = self.client.post(reverse("orders:address-set-default", args=[work["id"]]))
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertTrue(Address.objects.get(pk=work["id"]).is_default)
        self.assertFalse(Address.objects.get(pk=home["id"]).is_default)

    def test_only_one_default_survives(self):
        Address.objects.filter(customer=self.customer).delete()
        ids = [self._add(label=f"A{i}").data["id"] for i in range(3)]
        for address_id in ids:
            self.client.post(reverse("orders:address-set-default", args=[address_id]))
        self.assertEqual(
            Address.objects.filter(customer=self.customer, is_default=True).count(), 1
        )

    def test_default_first_in_the_list(self):
        """The order the checkout dropdown renders in."""
        Address.objects.filter(customer=self.customer).delete()
        self._add(label="Home")
        work = self._add(label="Work").data
        self.client.post(reverse("orders:address-set-default", args=[work["id"]]))
        listed = self.client.get(reverse("orders:address-list")).data["results"]
        self.assertEqual(listed[0]["id"], work["id"])

    def test_deleting_the_default_promotes_another(self):
        """A customer with addresses must never be left without a default, or
        checkout would open on nothing."""
        Address.objects.filter(customer=self.customer).delete()
        home = self._add(label="Home").data
        self._add(label="Work")
        self.client.delete(reverse("orders:address-detail", args=[home["id"]]))
        self.assertEqual(
            Address.objects.filter(customer=self.customer, is_default=True).count(), 1
        )

    def test_deleting_the_last_address_is_fine(self):
        Address.objects.filter(customer=self.customer).delete()
        only = self._add(label="Home").data
        resp = self.client.delete(reverse("orders:address-detail", args=[only["id"]]))
        self.assertEqual(resp.status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(Address.objects.filter(customer=self.customer).count(), 0)

    def test_removing_an_address_used_by_an_order_does_not_error(self):
        """Order.address is PROTECTed, so a plain delete would raise a database
        error in the customer's face. The most ordinary thing a customer can do
        must not produce a crash page."""
        self.client.post(reverse("orders:order-list"), self.checkout_payload(), format="json")
        resp = self.client.delete(
            reverse("orders:address-detail", args=[self.address.id])
        )
        self.assertEqual(resp.status_code, status.HTTP_204_NO_CONTENT)

    def test_an_ordered_to_address_is_archived_not_destroyed(self):
        """Where an order was delivered is a record the department keeps."""
        self.client.post(reverse("orders:order-list"), self.checkout_payload(), format="json")
        self.client.delete(reverse("orders:address-detail", args=[self.address.id]))
        self.address.refresh_from_db()
        self.assertTrue(self.address.is_archived)

    def test_an_archived_address_disappears_from_the_address_book(self):
        self.client.post(reverse("orders:order-list"), self.checkout_payload(), format="json")
        self.client.delete(reverse("orders:address-detail", args=[self.address.id]))
        listed = self.client.get(reverse("orders:address-list")).data["results"]
        self.assertEqual(listed, [])

    def test_the_order_still_shows_where_it_went(self):
        order = self.client.post(
            reverse("orders:order-list"), self.checkout_payload(), format="json"
        ).data
        self.client.delete(reverse("orders:address-detail", args=[self.address.id]))
        again = self.client.get(reverse("orders:order-detail", args=[order["id"]])).data
        self.assertEqual(again["address_detail"]["line"], "House 1")

    def test_an_unused_address_is_really_deleted(self):
        """Nothing references it, so there is no reason to keep clutter."""
        spare = self._add(label="Spare").data
        self.client.delete(reverse("orders:address-detail", args=[spare["id"]]))
        self.assertFalse(Address.objects.filter(pk=spare["id"]).exists())

    def test_archiving_the_default_promotes_a_live_address(self):
        other = self._add(label="Second").data
        self.client.post(reverse("orders:address-set-default", args=[self.address.id]))
        self.client.post(reverse("orders:order-list"), self.checkout_payload(), format="json")
        self.client.delete(reverse("orders:address-detail", args=[self.address.id]))
        self.assertTrue(Address.objects.get(pk=other["id"]).is_default)
        self.address.refresh_from_db()
        self.assertFalse(self.address.is_default)

    def test_an_archived_address_cannot_be_made_default_again(self):
        self.client.post(reverse("orders:order-list"), self.checkout_payload(), format="json")
        self.client.delete(reverse("orders:address-detail", args=[self.address.id]))
        resp = self.client.post(
            reverse("orders:address-set-default", args=[self.address.id])
        )
        self.assertEqual(resp.status_code, status.HTTP_404_NOT_FOUND)

    def test_cannot_touch_another_customers_address(self):
        theirs = Address.objects.create(
            customer=self.other_customer, label="Home", line="Far away",
            pincode="676301", phone="9000000005",
        )
        resp = self.client.post(reverse("orders:address-set-default", args=[theirs.id]))
        self.assertEqual(resp.status_code, status.HTTP_404_NOT_FOUND)

    def test_is_default_cannot_be_set_by_writing_the_field(self):
        """Going through set-default is what keeps a single default true."""
        Address.objects.filter(customer=self.customer).delete()
        self._add(label="Home")
        second = self._add(label="Work").data
        self.client.patch(
            reverse("orders:address-detail", args=[second["id"]]), {"is_default": True}
        )
        self.assertFalse(Address.objects.get(pk=second["id"]).is_default)


class FulfilmentTests(OrderFixtureMixin, APITestCase):
    def setUp(self):
        super().setUp()
        self.client.force_authenticate(self.customer)
        order = self.client.post(
            reverse("orders:order-list"), self.checkout_payload(), format="json"
        ).data
        # Fulfilments start hidden from their seller until the office approves
        # the order, so release it before testing what a farmer can do with one.
        self.client.force_authenticate(self.primary)
        self.client.post(reverse("orders:order-approve", args=[order["id"]]))
        self.client.force_authenticate(None)

    def _farmer_fulfilment(self, farmer):
        return farmer.fulfilments.get()

    def test_farmer_sees_own_fulfilment_with_customer_details(self):
        self.client.force_authenticate(self.farmer_a)
        resp = self.client.get(reverse("orders:fulfilment-list"))
        self.assertEqual(len(resp.data["results"]), 1)
        row = resp.data["results"][0]
        self.assertEqual(row["customer_name"], "Asha")
        self.assertEqual(row["customer_phone"], "9000000004")
        self.assertIn("delivery_address", row)

    def test_farmer_cannot_see_other_farmers_fulfilment(self):
        ful_b = self._farmer_fulfilment(self.farmer_b)
        self.client.force_authenticate(self.farmer_a)
        resp = self.client.get(reverse("orders:fulfilment-detail", args=[ful_b.id]))
        self.assertEqual(resp.status_code, status.HTTP_404_NOT_FOUND)

    def test_farmer_updates_own_delivery_status(self):
        ful = self._farmer_fulfilment(self.farmer_a)
        self.client.force_authenticate(self.farmer_a)
        resp = self.client.patch(
            reverse("orders:fulfilment-detail", args=[ful.id]),
            {"delivery_status": DeliveryStatus.DELIVERED},
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        ful.refresh_from_db()
        self.assertEqual(ful.delivery_status, DeliveryStatus.DELIVERED)

    def test_farmer_cannot_assign_deliverer(self):
        ful = self._farmer_fulfilment(self.farmer_a)
        self.client.force_authenticate(self.farmer_a)
        resp = self.client.patch(
            reverse("orders:fulfilment-detail", args=[ful.id]),
            {"assigned_to": "Someone"},
        )
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_controller_can_assign_deliverer(self):
        ful = self._farmer_fulfilment(self.farmer_a)
        self.client.force_authenticate(self.primary)
        resp = self.client.patch(
            reverse("orders:fulfilment-detail", args=[ful.id]),
            {"assigned_to": "Delivery Dept"},
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        ful.refresh_from_db()
        self.assertEqual(ful.assigned_to, "Delivery Dept")

    def test_customer_cannot_list_fulfilments(self):
        self.client.force_authenticate(self.customer)
        resp = self.client.get(reverse("orders:fulfilment-list"))
        self.assertEqual(len(resp.data["results"]), 0)


class ServiceabilityTests(OrderFixtureMixin, APITestCase):
    def test_checkout_rejected_for_unserviceable_pincode(self):
        far = Address.objects.create(
            customer=self.customer, label="Away", line="Somewhere", pincode="999999", phone="9"
        )
        self.client.force_authenticate(self.customer)
        payload = self.checkout_payload()
        payload["address"] = far.id
        resp = self.client.post(reverse("orders:order-list"), payload, format="json")
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Order.objects.count(), 0)

    def test_customer_can_read_serviceable_areas(self):
        self.client.force_authenticate(self.customer)
        resp = self.client.get(reverse("orders:serviceablearea-list"))
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertTrue(any(a["pincode"] == "676301" for a in resp.data["results"]))

    def test_customer_cannot_add_area(self):
        self.client.force_authenticate(self.customer)
        resp = self.client.post(reverse("orders:serviceablearea-list"), {"pincode": "676555"})
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_controller_can_add_area(self):
        self.client.force_authenticate(self.primary)
        resp = self.client.post(
            reverse("orders:serviceablearea-list"),
            {"pincode": "676555", "place_name": "New area"},
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)



class OrderApprovalTests(OrderFixtureMixin, APITestCase):
    """The office sees every order first. A farmer learns about their part of it
    only once a controller has approved it."""

    def setUp(self):
        super().setUp()
        self.secondary = User.objects.create_user(
            phone="9000000009", role=Role.SECONDARY_CONTROLLER, password="pass12"
        )
        self.client.force_authenticate(self.customer)
        self.order = Order.objects.get(
            pk=self.client.post(
                reverse("orders:order-list"), self.checkout_payload(), format="json"
            ).data["id"]
        )
        self.client.force_authenticate(None)

    def _fulfilments_visible_to(self, user):
        self.client.force_authenticate(user)
        return self.client.get(reverse("orders:fulfilment-list")).data["results"]

    def test_new_fulfilments_start_awaiting_approval(self):
        statuses = set(
            self.order.fulfilments.values_list("delivery_status", flat=True)
        )
        self.assertEqual(statuses, {DeliveryStatus.AWAITING_APPROVAL})

    def test_farmer_cannot_see_an_unapproved_order(self):
        self.assertEqual(self._fulfilments_visible_to(self.farmer_a), [])

    def test_controller_sees_it_immediately(self):
        self.client.force_authenticate(self.primary)
        orders = self.client.get(reverse("orders:order-list")).data["results"]
        self.assertEqual(len(orders), 1)
        self.assertTrue(orders[0]["needs_approval"])

    def test_approving_reveals_it_to_the_farmer(self):
        self.client.force_authenticate(self.primary)
        resp = self.client.post(reverse("orders:order-approve", args=[self.order.id]))
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertFalse(resp.data["needs_approval"])
        self.assertEqual(len(self._fulfilments_visible_to(self.farmer_a)), 1)

    def test_approving_releases_every_seller_in_the_order(self):
        self.client.force_authenticate(self.primary)
        self.client.post(reverse("orders:order-approve", args=[self.order.id]))
        self.assertEqual(len(self._fulfilments_visible_to(self.farmer_a)), 1)
        self.assertEqual(len(self._fulfilments_visible_to(self.farmer_b)), 1)

    def test_the_approver_is_recorded(self):
        self.client.force_authenticate(self.primary)
        self.client.post(reverse("orders:order-approve", args=[self.order.id]))
        self.order.refresh_from_db()
        self.assertEqual(self.order.approved_by, self.primary)
        self.assertIsNotNone(self.order.approved_at)

    def test_approving_twice_is_refused_and_keeps_the_first_approver(self):
        self.client.force_authenticate(self.primary)
        self.client.post(reverse("orders:order-approve", args=[self.order.id]))
        self.client.force_authenticate(self.secondary)
        resp = self.client.post(reverse("orders:order-approve", args=[self.order.id]))
        self.assertEqual(resp.status_code, status.HTTP_409_CONFLICT)
        self.order.refresh_from_db()
        self.assertEqual(self.order.approved_by, self.primary)

    def test_a_farmer_cannot_approve_their_own_order(self):
        self.client.force_authenticate(self.farmer_a)
        resp = self.client.post(reverse("orders:order-approve", args=[self.order.id]))
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_a_customer_cannot_approve_their_own_order(self):
        self.client.force_authenticate(self.customer)
        resp = self.client.post(reverse("orders:order-approve", args=[self.order.id]))
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_a_farmer_cannot_start_delivery_before_approval(self):
        """Not just hidden: unreachable. A farmer who kept an old id cannot act
        on an order the office has not released."""
        fulfilment = self.order.fulfilments.get(seller=self.farmer_a)
        self.client.force_authenticate(self.farmer_a)
        resp = self.client.patch(
            reverse("orders:fulfilment-detail", args=[fulfilment.id]),
            {"delivery_status": DeliveryStatus.OUT_FOR_DELIVERY},
        )
        self.assertEqual(resp.status_code, status.HTTP_404_NOT_FOUND)
        fulfilment.refresh_from_db()
        self.assertEqual(fulfilment.delivery_status, DeliveryStatus.AWAITING_APPROVAL)

    def test_a_farmer_can_deliver_once_approved(self):
        fulfilment = self.order.fulfilments.get(seller=self.farmer_a)
        self.client.force_authenticate(self.primary)
        self.client.post(reverse("orders:order-approve", args=[self.order.id]))
        self.client.force_authenticate(self.farmer_a)
        resp = self.client.patch(
            reverse("orders:fulfilment-detail", args=[fulfilment.id]),
            {"delivery_status": DeliveryStatus.OUT_FOR_DELIVERY},
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)

    def test_the_customer_still_sees_their_own_order_while_it_waits(self):
        """Their order is not hidden from them; it is only the seller who waits."""
        self.client.force_authenticate(self.customer)
        orders = self.client.get(reverse("orders:order-list")).data["results"]
        self.assertEqual(len(orders), 1)


class DeliveryChargeTests(OrderFixtureMixin, APITestCase):
    """Each pincode sets its own minimum order and delivery charge. Spend the
    minimum and delivery is free; spend less and the charge is added."""

    def setUp(self):
        super().setUp()
        self.area = ServiceableArea.objects.get(pincode="676301")
        self.area.minimum_order_value = Decimal("250.00")
        self.area.delivery_charge = Decimal("40.00")
        self.area.save()
        self.client.force_authenticate(self.customer)

    def _order(self, qty):
        return self.client.post(
            reverse("orders:order-list"),
            self.checkout_payload(items=[{"listing": self.listing_a.id, "qty": qty}]),
            format="json",
        )

    def test_below_the_minimum_is_charged(self):
        resp = self._order("2")
        self.assertEqual(Decimal(resp.data["items_total"]), Decimal("80.00"))
        self.assertEqual(Decimal(resp.data["delivery_charge"]), Decimal("40.00"))
        self.assertEqual(Decimal(resp.data["total"]), Decimal("120.00"))

    def test_reaching_the_minimum_is_free(self):
        resp = self._order("7")
        self.assertEqual(Decimal(resp.data["delivery_charge"]), Decimal("0.00"))
        self.assertEqual(Decimal(resp.data["total"]), Decimal("280.00"))

    def test_exactly_the_minimum_is_free(self):
        """The boundary a customer is most likely to land on deliberately."""
        self.area.minimum_order_value = Decimal("80.00")
        self.area.save()
        resp = self._order("2")
        self.assertEqual(Decimal(resp.data["delivery_charge"]), Decimal("0.00"))

    def test_an_unconfigured_pincode_charges_nothing(self):
        """Defaults are zero, so a pincode nobody has set up behaves as before."""
        self.area.minimum_order_value = Decimal("0.00")
        self.area.delivery_charge = Decimal("0.00")
        self.area.save()
        resp = self._order("1")
        self.assertEqual(Decimal(resp.data["delivery_charge"]), Decimal("0.00"))

    def test_the_charge_is_not_taken_from_the_client(self):
        """What a customer pays is never something their phone decides."""
        payload = self.checkout_payload(items=[{"listing": self.listing_a.id, "qty": "2"}])
        payload["delivery_charge"] = "0.00"
        payload["total"] = "80.00"
        resp = self.client.post(reverse("orders:order-list"), payload, format="json")
        self.assertEqual(Decimal(resp.data["delivery_charge"]), Decimal("40.00"))
        self.assertEqual(Decimal(resp.data["total"]), Decimal("120.00"))

    def test_each_pincode_has_its_own_terms(self):
        # 676509 is seeded by a data migration, so configure it rather than add it.
        far, _ = ServiceableArea.objects.get_or_create(
            pincode="676509", defaults={"place_name": "Far village"}
        )
        far.is_active = True
        far.minimum_order_value = Decimal("500.00")
        far.delivery_charge = Decimal("90.00")
        far.save()
        far_address = Address.objects.create(
            customer=self.customer, label="Far", line="Far house",
            pincode=far.pincode, phone="9000000004",
        )
        payload = self.checkout_payload(items=[{"listing": self.listing_a.id, "qty": "2"}])
        payload["address"] = far_address.id
        resp = self.client.post(reverse("orders:order-list"), payload, format="json")
        self.assertEqual(Decimal(resp.data["delivery_charge"]), Decimal("90.00"))

    def test_the_delivery_charge_is_not_a_ledger_line(self):
        """It is a department fee, not produce income, so no farmer has a share
        of it and it never enters the hash-chained ledger."""
        resp = self._order("2")
        order = Order.objects.get(pk=resp.data["id"])
        self.client.force_authenticate(self.primary)
        self.client.post(reverse("orders:order-confirm-payment", args=[order.id]))
        booked = sum(e.gross_amount for e in order.ledger_entries.all())
        self.assertEqual(booked, Decimal("80.00"))

    def test_controllers_set_the_terms(self):
        self.client.force_authenticate(self.primary)
        resp = self.client.patch(
            reverse("orders:serviceablearea-detail", args=[self.area.id]),
            {"minimum_order_value": "300.00", "delivery_charge": "55.00"},
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.area.refresh_from_db()
        self.assertEqual(self.area.minimum_order_value, Decimal("300.00"))

    def test_a_customer_cannot_set_the_terms(self):
        resp = self.client.patch(
            reverse("orders:serviceablearea-detail", args=[self.area.id]),
            {"delivery_charge": "0.00"},
        )
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)


class PickupOrderTests(OrderFixtureMixin, APITestCase):
    """The customer buys in the app and collects it themselves."""

    def setUp(self):
        super().setUp()
        area = ServiceableArea.objects.get(pincode="676301")
        area.minimum_order_value = Decimal("250.00")
        area.delivery_charge = Decimal("40.00")
        area.save()
        self.client.force_authenticate(self.customer)

    def _pickup(self, **extra):
        payload = self.checkout_payload(items=[{"listing": self.listing_a.id, "qty": "1"}])
        payload["fulfilment_method"] = "pickup"
        payload.update(extra)
        return self.client.post(reverse("orders:order-list"), payload, format="json")

    def test_collecting_is_never_charged_for_delivery(self):
        """Nobody is travelling, so the minimum does not apply either."""
        resp = self._pickup()
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Decimal(resp.data["delivery_charge"]), Decimal("0.00"))
        self.assertEqual(Decimal(resp.data["total"]), Decimal("40.00"))

    def test_collection_works_outside_the_delivery_areas(self):
        """Someone willing to travel to the office is not limited by where the
        department delivers."""
        outside = Address.objects.create(
            customer=self.customer, label="Away", line="Another district",
            pincode="999999", phone="9000000004",
        )
        resp = self._pickup(address=outside.id)
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)

    def test_delivery_outside_the_areas_is_still_refused(self):
        outside = Address.objects.create(
            customer=self.customer, label="Away", line="Another district",
            pincode="999999", phone="9000000004",
        )
        payload = self.checkout_payload(items=[{"listing": self.listing_a.id, "qty": "1"}])
        payload["address"] = outside.id
        resp = self.client.post(reverse("orders:order-list"), payload, format="json")
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_defaults_to_delivery_when_not_said(self):
        """Older clients that do not send the field must keep working."""
        payload = self.checkout_payload(items=[{"listing": self.listing_a.id, "qty": "1"}])
        resp = self.client.post(reverse("orders:order-list"), payload, format="json")
        self.assertEqual(resp.data["fulfilment_method"], "delivery")

    def test_the_money_still_goes_through_the_department(self):
        """Collection changes who carries the produce, not who holds the money."""
        resp = self._pickup()
        order = Order.objects.get(pk=resp.data["id"])
        self.client.force_authenticate(self.primary)
        self.client.post(reverse("orders:order-confirm-payment", args=[order.id]))
        self.assertTrue(order.ledger_entries.exists())


class VoidOrderTests(OrderFixtureMixin, APITestCase):
    """Writing off an order that was a prank, a mistake, or a scam."""

    def setUp(self):
        super().setUp()
        self.client.force_authenticate(self.customer)
        self.order = Order.objects.get(
            pk=self.client.post(
                reverse("orders:order-list"), self.checkout_payload(), format="json"
            ).data["id"]
        )
        self.client.force_authenticate(self.primary)

    def _void(self, reason="Prank order, customer denies placing it"):
        return self.client.post(
            reverse("orders:order-void", args=[self.order.id]), {"reason": reason}
        )

    def test_a_controller_can_void_an_order(self):
        resp = self._void()
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.order.refresh_from_db()
        self.assertTrue(self.order.is_void)

    def test_who_voided_it_and_why_is_recorded(self):
        self._void(reason="Duplicate of order 12")
        self.order.refresh_from_db()
        self.assertEqual(self.order.voided_by, self.primary)
        self.assertEqual(self.order.void_reason, "Duplicate of order 12")
        self.assertIsNotNone(self.order.voided_at)

    def test_a_reason_is_required(self):
        resp = self._void(reason="   ")
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.order.refresh_from_db()
        self.assertFalse(self.order.is_void)

    def test_the_stock_goes_back(self):
        """Nothing was really sold, so the produce is available again."""
        self.listing_a.refresh_from_db()
        after_order = self.listing_a.stock_qty
        self._void()
        self.listing_a.refresh_from_db()
        self.assertEqual(self.listing_a.stock_qty, after_order + Decimal("2"))

    def test_an_item_that_sold_out_can_sell_again(self):
        sold_out = self._listing(self.farmer_a, self.potato, price="40.00", stock="2")
        self.client.force_authenticate(self.customer)
        order = Order.objects.get(
            pk=self.client.post(
                reverse("orders:order-list"),
                self.checkout_payload(items=[{"listing": sold_out.id, "qty": "2"}]),
                format="json",
            ).data["id"]
        )
        sold_out.refresh_from_db()
        self.assertEqual(sold_out.status, ListingStatus.OUT_OF_STOCK)

        self.client.force_authenticate(self.primary)
        self.client.post(reverse("orders:order-void", args=[order.id]), {"reason": "Scam"})
        sold_out.refresh_from_db()
        self.assertEqual(sold_out.status, ListingStatus.LIVE)
        self.assertEqual(sold_out.stock_qty, Decimal("2"))

    def test_delivered_produce_does_not_come_back(self):
        """If a farmer has already handed produce over it is gone, whatever the
        office decides about the money."""
        self.client.post(reverse("orders:order-approve", args=[self.order.id]))
        fulfilment = self.order.fulfilments.first()
        self.client.patch(
            reverse("orders:fulfilment-detail", args=[fulfilment.id]),
            {"delivery_status": DeliveryStatus.DELIVERED},
        )
        listing = fulfilment.items.first().listing
        listing.refresh_from_db()
        before = listing.stock_qty
        self._void()
        listing.refresh_from_db()
        self.assertEqual(listing.stock_qty, before)

    def test_the_fulfilments_are_cancelled(self):
        self._void()
        statuses = set(self.order.fulfilments.values_list("delivery_status", flat=True))
        self.assertEqual(statuses, {DeliveryStatus.CANCELLED})

    def test_a_voided_order_never_reaches_the_ledger(self):
        self._void()
        resp = self.client.post(
            reverse("orders:order-confirm-payment", args=[self.order.id])
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(self.order.ledger_entries.exists())

    def test_an_order_already_in_the_ledger_cannot_be_voided(self):
        """The ledger is append-only, so the way back is a refund, not an edit."""
        self.client.post(reverse("orders:order-confirm-payment", args=[self.order.id]))
        resp = self._void()
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.order.refresh_from_db()
        self.assertFalse(self.order.is_void)

    def test_voiding_twice_is_refused(self):
        self._void()
        resp = self._void()
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_a_voided_order_cannot_be_approved(self):
        self._void()
        resp = self.client.post(reverse("orders:order-approve", args=[self.order.id]))
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_a_farmer_cannot_void_an_order(self):
        self.client.force_authenticate(self.farmer_a)
        resp = self._void()
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_a_customer_cannot_void_their_own_order(self):
        self.client.force_authenticate(self.customer)
        resp = self._void()
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_the_response_shows_the_order_as_voided(self):
        """The dashboard reads this straight back, so it must not be the copy
        loaded before the fulfilments were cancelled."""
        data = self._void().data
        self.assertTrue(data["is_void"])
        self.assertEqual(
            {f["delivery_status"] for f in data["fulfilments"]},
            {DeliveryStatus.CANCELLED},
        )


class TestAccountTests(OrderFixtureMixin, APITestCase):
    """An account the office uses to try the app. Its orders never count."""

    def setUp(self):
        super().setUp()
        self.customer.is_test_account = True
        self.customer.save(update_fields=["is_test_account"])

    def _place(self):
        self.client.force_authenticate(self.customer)
        return Order.objects.get(
            pk=self.client.post(
                reverse("orders:order-list"), self.checkout_payload(), format="json"
            ).data["id"]
        )

    def test_an_order_from_a_test_account_is_marked(self):
        self.assertTrue(self._place().is_test)

    def test_a_real_account_places_real_orders(self):
        self.client.force_authenticate(self.other_customer)
        address = Address.objects.create(
            customer=self.other_customer, label="Home", line="Somewhere",
            pincode="676301", phone="9000000005",
        )
        payload = self.checkout_payload(items=[{"listing": self.listing_a.id, "qty": "1"}])
        payload["address"] = address.id
        order = Order.objects.get(
            pk=self.client.post(reverse("orders:order-list"), payload, format="json").data["id"]
        )
        self.assertFalse(order.is_test)

    def test_a_test_order_writes_nothing_to_the_ledger(self):
        order = self._place()
        self.client.force_authenticate(self.primary)
        self.client.post(reverse("orders:order-confirm-payment", args=[order.id]))
        self.assertFalse(order.ledger_entries.exists())

    def test_the_flag_is_copied_at_checkout_not_read_later(self):
        """Unflagging the account must not turn past test orders into real ones."""
        order = self._place()
        self.customer.is_test_account = False
        self.customer.save(update_fields=["is_test_account"])
        order.refresh_from_db()
        self.assertTrue(order.is_test)

    def test_orders_placed_before_flagging_stay_real(self):
        self.customer.is_test_account = False
        self.customer.save(update_fields=["is_test_account"])
        order = self._place()
        self.assertFalse(order.is_test)

    def test_a_controller_can_flag_an_account(self):
        self.client.force_authenticate(self.primary)
        resp = self.client.patch(
            reverse("customer-detail", args=[self.other_customer.id]),
            {"is_test_account": True},
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.other_customer.refresh_from_db()
        self.assertTrue(self.other_customer.is_test_account)

    def test_a_customer_cannot_flag_themselves(self):
        self.client.force_authenticate(self.customer)
        resp = self.client.patch(
            reverse("customer-detail", args=[self.customer.id]),
            {"is_test_account": False},
        )
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)
