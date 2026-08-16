"""Listings API tests: lifecycle (§5) and the §3 permission matrix."""

from __future__ import annotations

from decimal import Decimal
from io import BytesIO
from urllib.parse import urlparse

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.urls import reverse
from PIL import Image
from rest_framework import status
from rest_framework.test import APITestCase

DB_STORAGES = {
    "default": {"BACKEND": "apps.filestore.storage.DatabaseStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}

from apps.accounts.models import Role, User
from apps.catalogue.models import CatalogueItem, Section, Unit

from .models import Listing, ListingStatus


def make_image(name="p.png"):
    buf = BytesIO()
    Image.new("RGB", (8, 8)).save(buf, "PNG")
    buf.seek(0)
    return SimpleUploadedFile(name, buf.read(), content_type="image/png")


class ListingFixtureMixin:
    def setUp(self):
        super().setUp()
        self.primary = User.objects.create_user(
            phone="9000000001", role=Role.PRIMARY_CONTROLLER, password="pass12"
        )
        self.secondary = User.objects.create_user(
            phone="9000000002", role=Role.SECONDARY_CONTROLLER, password="pass12"
        )
        self.farmer = User.objects.create_user(
            phone="9000000003", role=Role.FARMER, password="pass12", name="Ravi"
        )
        self.other_farmer = User.objects.create_user(
            phone="9000000005", role=Role.FARMER, password="pass12"
        )
        self.customer = User.objects.create_customer(phone="9000000004", password="pass12")

        self.veg = Section.objects.get(slug="fruits-vegetables")
        self.inputs = Section.objects.get(slug="inputs-micronutrients")
        self.unit = Unit.objects.create(name="Kg", created_by=self.primary)
        self.item = CatalogueItem.objects.create(
            section=self.veg,
            name_en="Potato",
            name_ml="ഉരുളക്കിഴങ്ങ്",
            default_unit=self.unit,
            created_by=self.primary,
        )
        self.inputs_item = CatalogueItem.objects.create(
            section=self.inputs,
            name_en="Urea",
            name_ml="യൂറിയ",
            default_unit=self.unit,
            created_by=self.primary,
        )

    def make_listing(
        self, seller=None, status_=ListingStatus.PENDING, stock="100", item=None,
        price="40.00", approved=None,
    ):
        return Listing.objects.create(
            catalogue_item=item or self.item,
            seller=seller or self.farmer,
            unit=self.unit,
            proposed_price=Decimal(price),
            approved_price=Decimal(approved) if approved is not None else None,
            stock_qty=Decimal(stock),
            status=status_,
            allow_home_delivery=True,
        )

    def payload(self, item=None):
        return {
            "catalogue_item": (item or self.item).id,
            "unit": self.unit.id,
            "proposed_price": "40.00",
            "stock_qty": "100",
        }


class ListingCreateTests(ListingFixtureMixin, APITestCase):
    def test_farmer_create_starts_pending_and_owned(self):
        self.client.force_authenticate(self.farmer)
        resp = self.client.post(reverse("listings:listing-list"), self.payload())
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        # Response must carry the full resource (id + status) for strict clients.
        self.assertIn("id", resp.data)
        self.assertEqual(resp.data["status"], ListingStatus.PENDING)
        listing = Listing.objects.get()
        self.assertEqual(listing.status, ListingStatus.PENDING)
        self.assertEqual(listing.seller, self.farmer)
        self.assertFalse(listing.is_department)

    def test_farmer_cannot_list_in_inputs_section(self):
        self.client.force_authenticate(self.farmer)
        resp = self.client.post(reverse("listings:listing-list"), self.payload(self.inputs_item))
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_customer_cannot_create(self):
        self.client.force_authenticate(self.customer)
        resp = self.client.post(reverse("listings:listing-list"), self.payload())
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_controller_department_listing_goes_live(self):
        self.client.force_authenticate(self.secondary)
        payload = {**self.payload(self.inputs_item), "is_department": True}
        resp = self.client.post(reverse("listings:listing-list"), payload)
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        listing = Listing.objects.get()
        self.assertTrue(listing.is_department)
        self.assertEqual(listing.status, ListingStatus.LIVE)
        self.assertEqual(listing.approved_price, Decimal("40.00"))


class ListingOnBehalfTests(ListingFixtureMixin, APITestCase):
    """A controller lists produce for a farmer who cannot use the app (§3)."""

    def test_controller_lists_for_farmer_goes_live_attributed_to_farmer(self):
        self.client.force_authenticate(self.primary)
        payload = {**self.payload(), "on_behalf_of": self.farmer.id}
        resp = self.client.post(reverse("listings:listing-list"), payload)
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        listing = Listing.objects.get()
        # Money and shares follow the seller, so the seller must be the farmer.
        self.assertEqual(listing.seller, self.farmer)
        self.assertEqual(listing.listed_by, self.primary)
        self.assertFalse(listing.is_department)
        self.assertEqual(listing.status, ListingStatus.LIVE)
        self.assertEqual(listing.approved_price, Decimal("40.00"))
        self.assertEqual(resp.data["seller_name"], "Ravi")
        self.assertEqual(resp.data["listed_by"], self.primary.id)

    def test_cannot_list_on_behalf_of_a_non_farmer(self):
        self.client.force_authenticate(self.primary)
        payload = {**self.payload(), "on_behalf_of": self.secondary.id}
        resp = self.client.post(reverse("listings:listing-list"), payload)
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("on_behalf_of", resp.data)

    def test_cannot_list_on_behalf_of_inactive_farmer(self):
        self.other_farmer.is_active = False
        self.other_farmer.save(update_fields=["is_active"])
        self.client.force_authenticate(self.primary)
        payload = {**self.payload(), "on_behalf_of": self.other_farmer.id}
        resp = self.client.post(reverse("listings:listing-list"), payload)
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_on_behalf_and_department_are_mutually_exclusive(self):
        self.client.force_authenticate(self.primary)
        payload = {**self.payload(), "on_behalf_of": self.farmer.id, "is_department": True}
        resp = self.client.post(reverse("listings:listing-list"), payload)
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_farmer_cannot_list_on_behalf_of_another(self):
        # A farmer passing on_behalf_of has it ignored: they list for themselves,
        # pending review as usual — never as another farmer.
        self.client.force_authenticate(self.farmer)
        payload = {**self.payload(), "on_behalf_of": self.other_farmer.id}
        resp = self.client.post(reverse("listings:listing-list"), payload)
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        listing = Listing.objects.get()
        self.assertEqual(listing.seller, self.farmer)
        self.assertIsNone(listing.listed_by)
        self.assertEqual(listing.status, ListingStatus.PENDING)


class ListingVisibilityTests(ListingFixtureMixin, APITestCase):
    def test_customer_sees_only_live(self):
        self.make_listing(status_=ListingStatus.PENDING)
        live = self.make_listing(status_=ListingStatus.LIVE)
        self.client.force_authenticate(self.customer)
        resp = self.client.get(reverse("listings:listing-list"))
        ids = [r["id"] for r in resp.data["results"]]
        self.assertEqual(ids, [live.id])

    def test_farmer_sees_own_pending(self):
        mine = self.make_listing(seller=self.farmer, status_=ListingStatus.PENDING)
        self.make_listing(seller=self.other_farmer, status_=ListingStatus.PENDING)
        self.client.force_authenticate(self.farmer)
        resp = self.client.get(reverse("listings:listing-list"))
        ids = {r["id"] for r in resp.data["results"]}
        self.assertIn(mine.id, ids)
        self.assertEqual(len(ids), 1)


class ListingLifecycleTests(ListingFixtureMixin, APITestCase):
    def test_controller_approve_sets_live_and_price(self):
        listing = self.make_listing()
        self.client.force_authenticate(self.secondary)
        resp = self.client.post(
            reverse("listings:listing-approve", args=[listing.id]),
            {"approved_price": "45.00", "allow_home_delivery": True},
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        listing.refresh_from_db()
        self.assertEqual(listing.status, ListingStatus.LIVE)
        self.assertEqual(listing.approved_price, Decimal("45.00"))

    def test_approve_defaults_to_proposed_price(self):
        listing = self.make_listing()
        self.client.force_authenticate(self.secondary)
        self.client.post(
            reverse("listings:listing-approve", args=[listing.id]),
            {"allow_home_delivery": True},
        )
        listing.refresh_from_db()
        self.assertEqual(listing.approved_price, Decimal("40.00"))

    def test_a_listing_cannot_go_live_with_no_way_to_receive_it(self):
        """The point of the whole feature: on sale means somebody can get it."""
        listing = self.make_listing()
        self.client.force_authenticate(self.secondary)
        resp = self.client.post(
            reverse("listings:listing-approve", args=[listing.id]),
            {"approved_price": "45.00"},
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        listing.refresh_from_db()
        self.assertEqual(listing.status, ListingStatus.PENDING)

    def test_farmer_cannot_approve(self):
        listing = self.make_listing()
        self.client.force_authenticate(self.farmer)
        resp = self.client.post(reverse("listings:listing-approve", args=[listing.id]), {})
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_controller_pull_is_soft_with_reason(self):
        listing = self.make_listing(status_=ListingStatus.LIVE)
        self.client.force_authenticate(self.secondary)
        resp = self.client.post(
            reverse("listings:listing-pull", args=[listing.id]),
            {"reason": "Spoiled stock"},
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        listing.refresh_from_db()
        self.assertEqual(listing.status, ListingStatus.PULLED)
        self.assertEqual(listing.pull_reason, "Spoiled stock")
        # Soft delist: row still exists.
        self.assertTrue(Listing.objects.filter(id=listing.id).exists())

    def test_farmer_cannot_pull(self):
        listing = self.make_listing(status_=ListingStatus.LIVE)
        self.client.force_authenticate(self.farmer)
        resp = self.client.post(
            reverse("listings:listing-pull", args=[listing.id]), {"reason": "x"}
        )
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_farmer_cannot_edit_live_listing(self):
        listing = self.make_listing(status_=ListingStatus.LIVE)
        self.client.force_authenticate(self.farmer)
        resp = self.client.patch(
            reverse("listings:listing-detail", args=[listing.id]),
            {"stock_qty": "5"},
        )
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_farmer_can_edit_own_pending_listing(self):
        listing = self.make_listing(status_=ListingStatus.PENDING)
        self.client.force_authenticate(self.farmer)
        resp = self.client.patch(
            reverse("listings:listing-detail", args=[listing.id]),
            {"stock_qty": "5"},
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        listing.refresh_from_db()
        self.assertEqual(listing.stock_qty, Decimal("5"))


class InventoryRollupTests(ListingFixtureMixin, APITestCase):
    def test_controller_sees_enriched_rollup(self):
        self.make_listing(seller=self.farmer, status_=ListingStatus.LIVE, stock="100", approved="40.00")
        self.make_listing(seller=self.other_farmer, status_=ListingStatus.LIVE, stock="50", approved="50.00")
        self.make_listing(status_=ListingStatus.PENDING, stock="999")  # excluded
        self.client.force_authenticate(self.primary)
        resp = self.client.get(reverse("listings:listing-inventory"))
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(resp.data), 1)
        row = resp.data[0]
        self.assertEqual(Decimal(row["total_stock"]), Decimal("150"))
        self.assertEqual(row["seller_count"], 2)
        self.assertEqual(row["unit_name"], "Kg")
        # Average of the two listed prices (40 + 50) / 2.
        self.assertEqual(Decimal(row["avg_listed_price"]), Decimal("45.00"))
        # No sales yet -> no sold average.
        self.assertIsNone(row["avg_sold_price"])
        # Per-seller breakdown is present.
        self.assertEqual(len(row["sellers"]), 2)
        self.assertIn(row["sellers"][0]["seller_name"], {"Ravi", self.other_farmer.phone})

    def test_inventory_shows_average_sold_price(self):
        from apps.orders.models import Address, PaymentMode
        from apps.orders.services import create_order

        live = self.make_listing(
            seller=self.farmer, status_=ListingStatus.LIVE, stock="100", approved="40.00"
        )
        address = Address.objects.create(
            customer=self.customer, line="x", pincode="676301", phone="9"
        )
        create_order(
            customer=self.customer, address=address, payment_mode=PaymentMode.COD_CASH,
            items=[{"listing": live.id, "qty": Decimal("2")}],
        )
        self.client.force_authenticate(self.primary)
        resp = self.client.get(reverse("listings:listing-inventory"))
        row = next(r for r in resp.data if r["catalogue_item"] == self.item.id)
        self.assertEqual(Decimal(row["avg_sold_price"]), Decimal("40.00"))

    def test_farmer_cannot_access_inventory(self):
        self.client.force_authenticate(self.farmer)
        resp = self.client.get(reverse("listings:listing-inventory"))
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)


class PriceHintTests(ListingFixtureMixin, APITestCase):
    def _url(self, item):
        return f'{reverse("listings:listing-price-hint")}?catalogue_item={item.id}'

    def test_market_average_and_department_price(self):
        self.make_listing(seller=self.farmer, status_=ListingStatus.LIVE, approved="40.00")
        self.make_listing(seller=self.other_farmer, status_=ListingStatus.LIVE, approved="50.00")
        Listing.objects.create(
            catalogue_item=self.item, seller=self.secondary, unit=self.unit,
            proposed_price=Decimal("60.00"), approved_price=Decimal("60.00"),
            stock_qty=Decimal("10"), status=ListingStatus.LIVE, is_department=True,
            allow_home_delivery=True,
        )
        self.client.force_authenticate(self.farmer)
        resp = self.client.get(self._url(self.item))
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(Decimal(resp.data["market_avg_price"]), Decimal("45.00"))
        self.assertEqual(Decimal(resp.data["department_price"]), Decimal("60.00"))
        # Suggested favours the peer market average when present.
        self.assertEqual(Decimal(resp.data["suggested_price"]), Decimal("45.00"))

    def test_falls_back_to_department_price(self):
        Listing.objects.create(
            catalogue_item=self.item, seller=self.secondary, unit=self.unit,
            proposed_price=Decimal("60.00"), approved_price=Decimal("60.00"),
            stock_qty=Decimal("10"), status=ListingStatus.LIVE, is_department=True,
            allow_home_delivery=True,
        )
        self.client.force_authenticate(self.farmer)
        resp = self.client.get(self._url(self.item))
        self.assertIsNone(resp.data["market_avg_price"])
        self.assertEqual(Decimal(resp.data["suggested_price"]), Decimal("60.00"))

    def test_no_data_returns_nulls(self):
        self.client.force_authenticate(self.farmer)
        resp = self.client.get(self._url(self.item))
        self.assertIsNone(resp.data["market_avg_price"])
        self.assertIsNone(resp.data["department_price"])
        self.assertIsNone(resp.data["suggested_price"])

    def test_requires_item_param(self):
        self.client.force_authenticate(self.farmer)
        resp = self.client.get(reverse("listings:listing-price-hint"))
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)


class StockVisibilityTests(ListingFixtureMixin, APITestCase):
    """Remaining stock is not shopfront information (§4). A customer learns the
    number only when it caps their own order, through check-quantity."""

    def setUp(self):
        super().setUp()
        self.listing = self.make_listing(
            status_=ListingStatus.LIVE, approved="40.00", stock="3"
        )

    def _detail(self):
        return self.client.get(reverse("listings:listing-detail", args=[self.listing.id]))

    def test_customer_does_not_see_stock(self):
        self.client.force_authenticate(self.customer)
        self.assertIsNone(self._detail().data["stock_qty"])

    def test_seller_sees_own_stock(self):
        self.client.force_authenticate(self.farmer)
        self.assertEqual(Decimal(self._detail().data["stock_qty"]), Decimal("3"))

    def test_controller_sees_stock(self):
        self.client.force_authenticate(self.secondary)
        self.assertEqual(Decimal(self._detail().data["stock_qty"]), Decimal("3"))

    def test_other_farmer_does_not_see_stock(self):
        self.client.force_authenticate(self.other_farmer)
        self.assertIsNone(self._detail().data["stock_qty"])

    def test_approve_response_keeps_stock_for_the_controller(self):
        """The lifecycle actions answer with the full record — they are only ever
        called by a controller."""
        pending = self.make_listing(stock="7")
        self.client.force_authenticate(self.secondary)
        resp = self.client.post(
            reverse("listings:listing-approve", args=[pending.id]),
            {"approved_price": "40.00", "allow_home_delivery": True},
        )
        self.assertEqual(Decimal(resp.data["stock_qty"]), Decimal("7"))


class CheckQuantityTests(ListingFixtureMixin, APITestCase):
    def setUp(self):
        super().setUp()
        self.listing = self.make_listing(
            status_=ListingStatus.LIVE, approved="40.00", stock="3"
        )
        self.url = reverse("listings:listing-check-quantity", args=[self.listing.id])

    def test_quantity_within_stock_is_ok_and_reveals_nothing(self):
        self.client.force_authenticate(self.customer)
        resp = self.client.post(self.url, {"qty": "2"})
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertTrue(resp.data["ok"])
        self.assertNotIn("available_qty", resp.data)

    def test_quantities_are_serialised_as_strings(self):
        """Strict clients (the Android app) parse these as strings, as they do
        every other quantity in this API."""
        self.client.force_authenticate(self.customer)
        resp = self.client.post(self.url, {"qty": "5"})
        self.assertIsInstance(resp.data["qty"], str)
        self.assertIsInstance(resp.data["available_qty"], str)

    def test_quantity_over_stock_returns_what_is_left(self):
        self.client.force_authenticate(self.customer)
        resp = self.client.post(self.url, {"qty": "5"})
        self.assertFalse(resp.data["ok"])
        self.assertEqual(Decimal(resp.data["available_qty"]), Decimal("3"))
        self.assertEqual(resp.data["unit_name"], "Kg")

    def test_exact_stock_is_ok(self):
        self.client.force_authenticate(self.customer)
        self.assertTrue(self.client.post(self.url, {"qty": "3"}).data["ok"])

    def test_zero_quantity_is_rejected(self):
        self.client.force_authenticate(self.customer)
        resp = self.client.post(self.url, {"qty": "0"})
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_pulled_listing_has_nothing_available(self):
        pulled = self.make_listing(status_=ListingStatus.PULLED, stock="9")
        self.client.force_authenticate(self.customer)
        resp = self.client.post(
            reverse("listings:listing-check-quantity", args=[pulled.id]), {"qty": "1"}
        )
        # A customer's queryset holds live listings only, so the listing is simply
        # not there; either way they cannot add it and learn no stock figure.
        self.assertEqual(resp.status_code, status.HTTP_404_NOT_FOUND)

    def test_anonymous_cannot_check(self):
        resp = self.client.post(self.url, {"qty": "1"})
        self.assertIn(
            resp.status_code, (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN)
        )


class ListingPhotoTests(ListingFixtureMixin, APITestCase):
    def test_owner_can_add_photo(self):
        listing = self.make_listing()
        self.client.force_authenticate(self.farmer)
        resp = self.client.post(
            reverse("listings:listing-add-photo", args=[listing.id]),
            {"image": make_image()},
            format="multipart",
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(listing.photos.count(), 1)

    def test_controller_can_add_photo_to_farmer_listing(self):
        """The office attaches photos from the dashboard for farmers who cannot,
        including on a farmer's live listing. A controller is trusted, so the
        photo is visible to customers at once with no verification pass."""
        listing = self.make_listing(status_=ListingStatus.LIVE, approved="40.00")
        self.client.force_authenticate(self.secondary)
        resp = self.client.post(
            reverse("listings:listing-add-photo", args=[listing.id]),
            {"image": make_image()},
            format="multipart",
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertTrue(listing.photos.get().is_approved)

    def test_controller_can_remove_an_approved_photo(self):
        """Reject is the removal path the dashboard uses for any photo, not only
        unverified ones — a controller can clear a bad photo off a live listing."""
        listing = self.make_listing(status_=ListingStatus.LIVE, approved="40.00")
        photo = listing.photos.create(image="listings/x/p.png", is_approved=True)
        self.client.force_authenticate(self.secondary)
        resp = self.client.post(
            reverse("listings:listing-reject-photo", args=[listing.id, photo.id])
        )
        self.assertEqual(resp.status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(listing.photos.count(), 0)

    def test_customer_cannot_add_photo(self):
        listing = self.make_listing(status_=ListingStatus.LIVE, approved="40.00")
        self.client.force_authenticate(self.customer)
        resp = self.client.post(
            reverse("listings:listing-add-photo", args=[listing.id]),
            {"image": make_image()},
            format="multipart",
        )
        self.assertIn(resp.status_code, (status.HTTP_403_FORBIDDEN, status.HTTP_404_NOT_FOUND))
        self.assertEqual(listing.photos.count(), 0)

    def test_non_owner_farmer_cannot_add_photo(self):
        listing = self.make_listing(seller=self.farmer)
        self.client.force_authenticate(self.other_farmer)
        resp = self.client.post(
            reverse("listings:listing-add-photo", args=[listing.id]),
            {"image": make_image()},
            format="multipart",
        )
        self.assertIn(resp.status_code, (status.HTTP_403_FORBIDDEN, status.HTTP_404_NOT_FOUND))

    def test_sixth_photo_rejected(self):
        listing = self.make_listing()
        self.client.force_authenticate(self.farmer)
        url = reverse("listings:listing-add-photo", args=[listing.id])
        for i in range(5):
            self.client.post(url, {"image": make_image(f"p{i}.png")}, format="multipart")
        resp = self.client.post(url, {"image": make_image("p6.png")}, format="multipart")
        self.assertEqual(resp.status_code, status.HTTP_409_CONFLICT)

    def test_oversized_photo_rejected(self):
        listing = self.make_listing()
        self.client.force_authenticate(self.farmer)
        # Cap far below any real image so a normal test PNG trips it.
        with self.settings(MAX_LISTING_PHOTO_BYTES=10):
            resp = self.client.post(
                reverse("listings:listing-add-photo", args=[listing.id]),
                {"image": make_image()},
                format="multipart",
            )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(listing.photos.count(), 0)

    def test_photo_on_pending_listing_is_approved(self):
        """A photo on a not-yet-live listing is reviewed with the listing, so it
        starts approved."""
        listing = self.make_listing(status_=ListingStatus.PENDING)
        self.client.force_authenticate(self.farmer)
        self.client.post(
            reverse("listings:listing-add-photo", args=[listing.id]),
            {"image": make_image()},
            format="multipart",
        )
        self.assertTrue(listing.photos.get().is_approved)

    def test_photo_on_live_listing_needs_verification(self):
        listing = self.make_listing(status_=ListingStatus.LIVE, approved="40.00")
        self.client.force_authenticate(self.farmer)
        resp = self.client.post(
            reverse("listings:listing-add-photo", args=[listing.id]),
            {"image": make_image()},
            format="multipart",
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertFalse(listing.photos.get().is_approved)

    def test_customer_does_not_see_unverified_photo(self):
        listing = self.make_listing(status_=ListingStatus.LIVE, approved="40.00")
        listing.photos.create(image="listings/x/p.png", is_approved=False)
        listing.photos.create(image="listings/x/q.png", is_approved=True)
        self.client.force_authenticate(self.customer)
        resp = self.client.get(reverse("listings:listing-detail", args=[listing.id]))
        self.assertEqual(len(resp.data["photos"]), 1)

    def test_owner_sees_own_unverified_photo(self):
        listing = self.make_listing(status_=ListingStatus.LIVE, approved="40.00")
        listing.photos.create(image="listings/x/p.png", is_approved=False)
        self.client.force_authenticate(self.farmer)
        resp = self.client.get(reverse("listings:listing-detail", args=[listing.id]))
        self.assertEqual(len(resp.data["photos"]), 1)

    def test_controller_approves_photo_then_customer_sees_it(self):
        listing = self.make_listing(status_=ListingStatus.LIVE, approved="40.00")
        photo = listing.photos.create(image="listings/x/p.png", is_approved=False)
        self.client.force_authenticate(self.secondary)
        # Pending queue lists it.
        queue = self.client.get(reverse("listings:listing-pending-photos"))
        self.assertEqual(len(queue.data), 1)
        # Approve it.
        resp = self.client.post(
            reverse("listings:listing-approve-photo", args=[listing.id, photo.id])
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        photo.refresh_from_db()
        self.assertTrue(photo.is_approved)
        # Customer now sees it.
        self.client.force_authenticate(self.customer)
        detail = self.client.get(reverse("listings:listing-detail", args=[listing.id]))
        self.assertEqual(len(detail.data["photos"]), 1)

    def test_controller_rejects_photo(self):
        listing = self.make_listing(status_=ListingStatus.LIVE, approved="40.00")
        photo = listing.photos.create(image="listings/x/p.png", is_approved=False)
        self.client.force_authenticate(self.secondary)
        resp = self.client.post(
            reverse("listings:listing-reject-photo", args=[listing.id, photo.id])
        )
        self.assertEqual(resp.status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(listing.photos.count(), 0)

    def test_farmer_cannot_access_pending_queue(self):
        self.client.force_authenticate(self.farmer)
        resp = self.client.get(reverse("listings:listing-pending-photos"))
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)


@override_settings(STORAGES=DB_STORAGES)
class DatabasePhotoStorageTests(ListingFixtureMixin, APITestCase):
    """With USE_DB_FILE_STORAGE on, an uploaded photo is stored as a DB row and
    served back by the public /files/ endpoint — no object storage needed."""

    def test_photo_stored_in_db_and_served(self):
        from apps.filestore.models import StoredFile

        listing = self.make_listing()
        self.client.force_authenticate(self.farmer)
        resp = self.client.post(
            reverse("listings:listing-add-photo", args=[listing.id]),
            {"image": make_image()},
            format="multipart",
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)

        # The bytes live in the database, and the URL points at /files/.
        self.assertEqual(StoredFile.objects.count(), 1)
        url = resp.data["image"]
        self.assertIn("/files/", url)

        # The public files endpoint serves the image bytes.
        served = self.client.get(urlparse(url).path)
        self.assertEqual(served.status_code, status.HTTP_200_OK)
        self.assertTrue(served["Content-Type"].startswith("image/"))
        self.assertEqual(served.content, StoredFile.objects.get().content)

    def test_rejecting_photo_cleans_up_stored_bytes(self):
        from apps.filestore.models import StoredFile

        listing = self.make_listing(status_=ListingStatus.LIVE, approved="40.00")
        self.client.force_authenticate(self.farmer)
        self.client.post(
            reverse("listings:listing-add-photo", args=[listing.id]),
            {"image": make_image()},
            format="multipart",
        )
        self.assertEqual(StoredFile.objects.count(), 1)
        photo = listing.photos.get()

        self.client.force_authenticate(self.secondary)
        self.client.post(
            reverse("listings:listing-reject-photo", args=[listing.id, photo.id])
        )
        self.assertEqual(listing.photos.count(), 0)
        self.assertEqual(StoredFile.objects.count(), 0)  # no orphaned bytes


class ShopFeedTests(ListingFixtureMixin, APITestCase):
    """?shop=1 answers "what could I buy", which is not the same question as
    "what listings can I see". A farmer manages their own produce on one screen
    and shops on another, and only the shop screen hides their own stock."""

    def setUp(self):
        super().setUp()
        self.mine = self.make_listing(
            seller=self.farmer, status_=ListingStatus.LIVE, approved="40.00"
        )
        self.theirs = self.make_listing(
            seller=self.other_farmer, status_=ListingStatus.LIVE, approved="35.00"
        )
        self.pending = self.make_listing(
            seller=self.other_farmer, status_=ListingStatus.PENDING
        )

    def _ids(self, resp):
        return {row["id"] for row in resp.data["results"]}

    def test_shop_hides_a_farmers_own_produce(self):
        self.client.force_authenticate(self.farmer)
        ids = self._ids(self.client.get(reverse("listings:listing-list"), {"shop": "1"}))
        self.assertNotIn(self.mine.id, ids)
        self.assertIn(self.theirs.id, ids)

    def test_shop_hides_listings_that_are_not_live(self):
        self.client.force_authenticate(self.farmer)
        ids = self._ids(self.client.get(reverse("listings:listing-list"), {"shop": "1"}))
        self.assertNotIn(self.pending.id, ids)

    def test_without_the_flag_a_farmer_still_sees_their_own_listings(self):
        """The My Listings screen must not lose anything to this change."""
        self.client.force_authenticate(self.farmer)
        ids = self._ids(self.client.get(reverse("listings:listing-list")))
        self.assertIn(self.mine.id, ids)

    def test_the_flag_changes_nothing_for_a_customer(self):
        self.client.force_authenticate(self.customer)
        plain = self._ids(self.client.get(reverse("listings:listing-list")))
        shop = self._ids(self.client.get(reverse("listings:listing-list"), {"shop": "1"}))
        self.assertEqual(plain, shop)
        self.assertEqual(shop, {self.mine.id, self.theirs.id})


class MalayalamNameTests(APITestCase):
    """The Malayalam name reaches the shop.

    The office types it into the catalogue and most people buying here read it
    first, so leaving it out of the listing payload meant they had to work out
    the English name from a photograph.
    """

    def setUp(self):
        self.controller = User.objects.create_user(
            phone="9000000001", role=Role.PRIMARY_CONTROLLER, password="pass12"
        )
        self.customer = User.objects.create_customer(
            phone="9000000004", password="pass12"
        )
        self.unit = Unit.objects.create(name="Kg", created_by=self.controller)
        item = CatalogueItem.objects.create(
            section=Section.objects.get(slug="fruits-vegetables"),
            name_en="Amaranthus", name_ml="ചീര",
            default_unit=self.unit, created_by=self.controller,
        )
        self.listing = Listing.objects.create(
            catalogue_item=item, seller=self.controller, unit=self.unit,
            proposed_price=Decimal("30.00"), approved_price=Decimal("30.00"),
            stock_qty=Decimal("10"), status=ListingStatus.LIVE,
            allow_home_delivery=True,
        )

    def test_a_shopper_is_given_the_malayalam_name(self):
        self.client.force_authenticate(self.customer)
        resp = self.client.get(reverse("listings:listing-list") + "?shop=1")
        row = next(r for r in resp.data["results"] if r["id"] == self.listing.id)
        self.assertEqual(row["item_name"], "Amaranthus")
        self.assertEqual(row["item_name_ml"], "ചീര")

    def test_the_detail_page_carries_it_too(self):
        self.client.force_authenticate(self.customer)
        resp = self.client.get(reverse("listings:listing-detail", args=[self.listing.id]))
        self.assertEqual(resp.data["item_name_ml"], "ചീര")
