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

from .models import Address, DeliveryStatus, Order, OrderItem, PaymentMode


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


class FulfilmentTests(OrderFixtureMixin, APITestCase):
    def setUp(self):
        super().setUp()
        self.client.force_authenticate(self.customer)
        self.client.post(reverse("orders:order-list"), self.checkout_payload(), format="json")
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
