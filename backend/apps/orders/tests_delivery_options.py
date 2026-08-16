"""How each item reaches the customer, chosen per item.

The rule the department asked for: a controller says, per listing, which of
three ways that produce can be handed over, and the customer picks from what is
allowed. A farmer who cannot travel can still sell at the farm gate while the
office delivers its own stock to the same customer on the same day.
"""

from __future__ import annotations

from decimal import Decimal

from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from apps.accounts.models import Role, User
from apps.catalogue.models import CatalogueItem, Section, Unit
from apps.listings.models import Listing, ListingStatus

from .models import (
    Address,
    DeliveryDistanceBand,
    DeliveryMethod,
    DeliveryStatus,
    Order,
    PaymentMode,
    ServiceableArea,
)


class DeliveryOptionsFixture(APITestCase):
    def setUp(self):
        super().setUp()
        self.primary = User.objects.create_user(
            phone="9000000001", role=Role.PRIMARY_CONTROLLER, password="pass12",
            name="Officer",
        )
        self.farmer = User.objects.create_user(
            phone="9000000002", role=Role.FARMER, password="pass12", name="Ravi",
            pickup_address="Ravi farm road", pickup_pincode="676555",
        )
        self.customer = User.objects.create_customer(
            phone="9000000004", password="pass12", name="Asha"
        )

        self.unit = Unit.objects.create(name="Kg", created_by=self.primary)
        section = Section.objects.get(slug="fruits-vegetables")
        self.item = CatalogueItem.objects.create(
            section=section, name_en="Tomato", name_ml="തക്കാളി",
            default_unit=self.unit, created_by=self.primary,
        )
        self.area = ServiceableArea.objects.get_or_create(
            pincode="676301",
            defaults={"place_name": "Makkaraparamba", "is_active": True},
        )[0]
        self.address = Address.objects.create(
            customer=self.customer, label="Home", line="House 1",
            pincode="676301", phone="9000000004",
        )

    def listing(self, *, seller=None, department=False, farm=False, office=False,
                home=False, price="30.00", stock="50"):
        return Listing.objects.create(
            catalogue_item=self.item, seller=seller or self.farmer, unit=self.unit,
            proposed_price=Decimal(price), approved_price=Decimal(price),
            stock_qty=Decimal(stock), status=ListingStatus.LIVE,
            is_department=department,
            allow_pickup_farmer=farm, allow_pickup_office=office,
            allow_home_delivery=home,
        )

    def checkout(self, lines, mode=PaymentMode.COD_CASH):
        self.client.force_authenticate(self.customer)
        return self.client.post(
            reverse("orders:order-list"),
            {"address": self.address.id, "payment_mode": mode, "items": lines},
            format="json",
        )


class ShopVisibilityTests(DeliveryOptionsFixture):
    """A listing nobody can receive is not offered for sale."""

    def test_a_listing_with_no_options_set_is_not_in_the_shop(self):
        self.listing()
        self.client.force_authenticate(self.customer)
        resp = self.client.get(reverse("listings:listing-list") + "?shop=1")
        self.assertEqual(resp.data["results"], [])

    def test_one_option_is_enough_to_be_on_sale(self):
        live = self.listing(farm=True)
        self.client.force_authenticate(self.customer)
        resp = self.client.get(reverse("listings:listing-list") + "?shop=1")
        self.assertEqual([r["id"] for r in resp.data["results"]], [live.id])

    def test_the_options_are_published_to_the_shop(self):
        self.listing(farm=True, home=True)
        self.client.force_authenticate(self.customer)
        row = self.client.get(reverse("listings:listing-list") + "?shop=1").data["results"][0]
        self.assertEqual(
            set(row["delivery_options"]), {"pickup_farmer", "home_delivery"}
        )


class ControllerSetsOptionsTests(DeliveryOptionsFixture):
    def test_approving_sets_the_options_and_the_price(self):
        pending = Listing.objects.create(
            catalogue_item=self.item, seller=self.farmer, unit=self.unit,
            proposed_price=Decimal("30.00"), stock_qty=Decimal("10"),
            status=ListingStatus.PENDING,
        )
        self.client.force_authenticate(self.primary)
        resp = self.client.post(
            reverse("listings:listing-approve", args=[pending.id]),
            {
                "approved_price": "32.00",
                "allow_pickup_farmer": True,
                "allow_pickup_office": False,
                "allow_home_delivery": True,
            },
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        pending.refresh_from_db()
        self.assertEqual(pending.status, ListingStatus.LIVE)
        self.assertTrue(pending.allow_pickup_farmer)
        self.assertFalse(pending.allow_pickup_office)

    def test_a_listing_cannot_go_live_with_no_way_to_receive_it(self):
        pending = Listing.objects.create(
            catalogue_item=self.item, seller=self.farmer, unit=self.unit,
            proposed_price=Decimal("30.00"), stock_qty=Decimal("10"),
            status=ListingStatus.PENDING,
        )
        self.client.force_authenticate(self.primary)
        resp = self.client.post(
            reverse("listings:listing-approve", args=[pending.id]),
            {"approved_price": "32.00"},
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        pending.refresh_from_db()
        self.assertEqual(pending.status, ListingStatus.PENDING)

    def test_options_can_be_changed_later_without_touching_the_price(self):
        live = self.listing(farm=True, home=True, price="30.00")
        self.client.force_authenticate(self.primary)
        resp = self.client.post(
            reverse("listings:listing-delivery-options", args=[live.id]),
            {
                "allow_pickup_farmer": True,
                "allow_pickup_office": False,
                "allow_home_delivery": False,
            },
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        live.refresh_from_db()
        self.assertEqual(live.delivery_options, ["pickup_farmer"])
        self.assertEqual(live.approved_price, Decimal("30.00"))

    def test_turning_every_option_off_is_refused(self):
        live = self.listing(home=True)
        self.client.force_authenticate(self.primary)
        resp = self.client.post(
            reverse("listings:listing-delivery-options", args=[live.id]),
            {
                "allow_pickup_farmer": False,
                "allow_pickup_office": False,
                "allow_home_delivery": False,
            },
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_a_farmer_cannot_set_their_own_delivery_options(self):
        live = self.listing(home=True)
        self.client.force_authenticate(self.farmer)
        resp = self.client.post(
            reverse("listings:listing-delivery-options", args=[live.id]),
            {
                "allow_pickup_farmer": True,
                "allow_pickup_office": True,
                "allow_home_delivery": True,
            },
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)


class CheckoutMethodTests(DeliveryOptionsFixture):
    def test_an_item_can_only_be_taken_the_way_the_office_allowed(self):
        farm_only = self.listing(farm=True)
        resp = self.checkout(
            [{"listing": farm_only.id, "qty": "1", "method": "home_delivery"}]
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Order.objects.count(), 0)

    def test_the_allowed_way_goes_through(self):
        farm_only = self.listing(farm=True)
        resp = self.checkout(
            [{"listing": farm_only.id, "qty": "1", "method": "pickup_farmer"}]
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        order = Order.objects.get()
        self.assertEqual(
            order.fulfilments.get().method, DeliveryMethod.PICKUP_FARMER
        )

    def test_with_one_option_the_customer_need_not_say(self):
        """An older app build, or a cart saved before this existed."""
        farm_only = self.listing(farm=True)
        resp = self.checkout([{"listing": farm_only.id, "qty": "1"}])
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(
            Order.objects.get().fulfilments.get().method, DeliveryMethod.PICKUP_FARMER
        )

    def test_with_several_options_the_customer_must_choose(self):
        both = self.listing(farm=True, home=True)
        resp = self.checkout([{"listing": both.id, "qty": "1"}])
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_a_listing_with_no_options_cannot_be_bought_at_all(self):
        unset = self.listing()
        resp = self.checkout([{"listing": unset.id, "qty": "1"}])
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)


class MixedBasketTests(DeliveryOptionsFixture):
    """The case that started all this: one basket, two different journeys."""

    def test_one_basket_can_hold_a_collection_and_a_delivery(self):
        beans = self.listing(farm=True)
        urea = self.listing(seller=self.primary, department=True, home=True)

        resp = self.checkout([
            {"listing": beans.id, "qty": "1", "method": "pickup_farmer"},
            {"listing": urea.id, "qty": "1", "method": "home_delivery"},
        ])
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)

        order = Order.objects.get()
        methods = set(order.fulfilments.values_list("method", flat=True))
        self.assertEqual(
            methods, {DeliveryMethod.PICKUP_FARMER, DeliveryMethod.HOME_DELIVERY}
        )

    def test_one_seller_two_methods_becomes_two_journeys(self):
        """Two ways of handing over the same farmer's produce are two trips."""
        collected = self.listing(farm=True)
        delivered = self.listing(home=True)

        self.checkout([
            {"listing": collected.id, "qty": "1", "method": "pickup_farmer"},
            {"listing": delivered.id, "qty": "1", "method": "home_delivery"},
        ])
        order = Order.objects.get()
        self.assertEqual(order.fulfilments.count(), 2)
        self.assertEqual(
            set(order.fulfilments.values_list("seller_id", flat=True)),
            {self.farmer.id},
        )

    def test_the_same_seller_and_method_stays_one_journey(self):
        one = self.listing(home=True)
        two = self.listing(home=True)
        self.checkout([
            {"listing": one.id, "qty": "1", "method": "home_delivery"},
            {"listing": two.id, "qty": "1", "method": "home_delivery"},
        ])
        self.assertEqual(Order.objects.get().fulfilments.count(), 1)


class ChargeTests(DeliveryOptionsFixture):
    def test_a_collection_is_never_charged(self):
        self.area.minimum_order_value = Decimal("500.00")
        self.area.delivery_charge = Decimal("40.00")
        self.area.save()

        farm = self.listing(farm=True)
        self.checkout([{"listing": farm.id, "qty": "1", "method": "pickup_farmer"}])
        order = Order.objects.get()
        self.assertEqual(order.delivery_charge, Decimal("0.00"))
        self.assertEqual(order.total, order.items_total)

    def test_collecting_from_the_office_is_never_charged_either(self):
        self.area.minimum_order_value = Decimal("500.00")
        self.area.delivery_charge = Decimal("40.00")
        self.area.save()

        office = self.listing(seller=self.primary, department=True, office=True)
        self.checkout([{"listing": office.id, "qty": "1", "method": "pickup_office"}])
        self.assertEqual(Order.objects.get().delivery_charge, Decimal("0.00"))

    def test_department_stock_is_priced_by_pincode_never_by_distance(self):
        """Even with a pickup pincode on the office account, which would
        otherwise drag department stock into the farmers' distance table."""
        self.area.minimum_order_value = Decimal("500.00")
        self.area.delivery_charge = Decimal("40.00")
        self.area.latitude, self.area.longitude = Decimal("11.0721"), Decimal("76.0854")
        self.area.save()
        far = ServiceableArea.objects.create(
            pincode="676999", place_name="Far", is_active=True,
            latitude=Decimal("11.4000"), longitude=Decimal("76.5000"),
        )
        self.primary.pickup_pincode = far.pincode
        self.primary.save(update_fields=["pickup_pincode"])
        DeliveryDistanceBand.objects.create(
            from_km=Decimal("0"), to_km=None,
            minimum_order_value=Decimal("9999.00"), delivery_charge=Decimal("99.00"),
        )

        urea = self.listing(seller=self.primary, department=True, home=True)
        self.checkout([{"listing": urea.id, "qty": "1", "method": "home_delivery"}])

        order = Order.objects.get()
        self.assertEqual(order.delivery_charge, Decimal("40.00"))
        self.assertIsNone(order.fulfilments.get().distance_km)

    def test_a_farmers_delivery_is_priced_by_distance(self):
        self.area.latitude, self.area.longitude = Decimal("11.0721"), Decimal("76.0854")
        self.area.save()
        ServiceableArea.objects.create(
            pincode="676555", place_name="Ravi village", is_active=True,
            latitude=Decimal("11.4000"), longitude=Decimal("76.5000"),
        )
        DeliveryDistanceBand.objects.create(
            from_km=Decimal("0"), to_km=None,
            minimum_order_value=Decimal("9999.00"), delivery_charge=Decimal("55.00"),
        )

        beans = self.listing(home=True)
        self.checkout([{"listing": beans.id, "qty": "1", "method": "home_delivery"}])

        order = Order.objects.get()
        self.assertEqual(order.delivery_charge, Decimal("55.00"))
        self.assertIsNotNone(order.fulfilments.get().distance_km)

    def test_an_all_collection_order_needs_no_serviceable_pincode(self):
        """Nobody is travelling to the customer, so where they live is not a
        reason to refuse the sale."""
        self.area.is_active = False
        self.area.save()

        farm = self.listing(farm=True)
        resp = self.checkout([{"listing": farm.id, "qty": "1", "method": "pickup_farmer"}])
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)

    def test_a_delivery_still_needs_a_serviceable_pincode(self):
        self.area.is_active = False
        self.area.save()

        home = self.listing(home=True)
        resp = self.checkout([{"listing": home.id, "qty": "1", "method": "home_delivery"}])
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)


class QuoteAgreesTests(DeliveryOptionsFixture):
    """The quote and the bill must still agree, now per method."""

    def test_the_quote_matches_a_mixed_basket(self):
        self.area.minimum_order_value = Decimal("500.00")
        self.area.delivery_charge = Decimal("40.00")
        self.area.save()

        beans = self.listing(farm=True)
        urea = self.listing(seller=self.primary, department=True, home=True)
        lines = [
            {"listing": beans.id, "qty": "1", "method": "pickup_farmer"},
            {"listing": urea.id, "qty": "2", "method": "home_delivery"},
        ]

        self.client.force_authenticate(self.customer)
        quoted = self.client.post(
            reverse("orders:order-quote"),
            {"address": self.address.id, "items": lines},
            format="json",
        ).data
        placed = self.checkout(lines).data

        self.assertEqual(quoted["total"], placed["total"])
        self.assertEqual(quoted["delivery_charge"], placed["delivery_charge"])

    def test_the_quote_names_the_method_for_each_slice(self):
        beans = self.listing(farm=True)
        self.client.force_authenticate(self.customer)
        data = self.client.post(
            reverse("orders:order-quote"),
            {
                "address": self.address.id,
                "items": [{"listing": beans.id, "qty": "1", "method": "pickup_farmer"}],
            },
            format="json",
        ).data
        self.assertEqual(data["sellers"][0]["method"], "pickup_farmer")
        self.assertEqual(data["delivery_charge"], "0.00")


class CollectionFlowTests(DeliveryOptionsFixture):
    """Collections have their own steps, and their own moment of readiness."""

    def setUp(self):
        super().setUp()
        farm = self.listing(farm=True)
        self.checkout([{"listing": farm.id, "qty": "1", "method": "pickup_farmer"}])
        self.order = Order.objects.get()
        self.client.force_authenticate(self.primary)
        self.client.post(reverse("orders:order-approve", args=[self.order.id]))
        self.fulfilment = self.order.fulfilments.get()

    def _set(self, value):
        return self.client.patch(
            reverse("orders:fulfilment-detail", args=[self.fulfilment.id]),
            {"delivery_status": value},
        )

    def test_a_collection_can_be_marked_ready(self):
        self.client.force_authenticate(self.farmer)
        resp = self._set(DeliveryStatus.READY_TO_COLLECT)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.fulfilment.refresh_from_db()
        self.assertEqual(self.fulfilment.delivery_status, DeliveryStatus.READY_TO_COLLECT)

    def test_a_collection_cannot_be_sent_out_for_delivery(self):
        self.client.force_authenticate(self.farmer)
        resp = self._set(DeliveryStatus.OUT_FOR_DELIVERY)
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_a_delivery_cannot_be_marked_ready_to_collect(self):
        home = self.listing(home=True)
        self.checkout([{"listing": home.id, "qty": "1", "method": "home_delivery"}])
        order = Order.objects.exclude(pk=self.order.pk).get()
        self.client.force_authenticate(self.primary)
        self.client.post(reverse("orders:order-approve", args=[order.id]))
        fulfilment = order.fulfilments.get()

        self.client.force_authenticate(self.farmer)
        resp = self.client.patch(
            reverse("orders:fulfilment-detail", args=[fulfilment.id]),
            {"delivery_status": DeliveryStatus.READY_TO_COLLECT},
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_handing_it_over_finishes_a_collection(self):
        self.client.force_authenticate(self.farmer)
        self._set(DeliveryStatus.READY_TO_COLLECT)
        resp = self._set(DeliveryStatus.DELIVERED)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)


class FarmerAddressDisclosureTests(DeliveryOptionsFixture):
    """The one place a customer is given a farmer's address."""

    def setUp(self):
        super().setUp()
        farm = self.listing(farm=True)
        self.checkout([{"listing": farm.id, "qty": "1", "method": "pickup_farmer"}])
        self.order = Order.objects.get()

    def _customer_sees(self):
        self.client.force_authenticate(self.customer)
        row = self.client.get(reverse("orders:order-detail", args=[self.order.id])).data
        return row["fulfilments"][0]["collect_from"]

    def test_it_is_withheld_until_the_office_approves(self):
        """Before approval the farmer has not even been told the order exists."""
        self.assertIsNone(self._customer_sees())

    def test_once_approved_the_customer_is_told_where_to_go(self):
        self.client.force_authenticate(self.primary)
        self.client.post(reverse("orders:order-approve", args=[self.order.id]))

        details = self._customer_sees()
        self.assertEqual(details["address"], "Ravi farm road")
        self.assertEqual(details["pincode"], "676555")
        self.assertEqual(details["phone"], "9000000002")

    def test_a_delivered_order_never_shows_a_farm_address(self):
        home = self.listing(home=True)
        self.checkout([{"listing": home.id, "qty": "1", "method": "home_delivery"}])
        order = Order.objects.exclude(pk=self.order.pk).get()
        self.client.force_authenticate(self.primary)
        self.client.post(reverse("orders:order-approve", args=[order.id]))

        self.client.force_authenticate(self.customer)
        row = self.client.get(reverse("orders:order-detail", args=[order.id])).data
        self.assertIsNone(row["fulfilments"][0]["collect_from"])
