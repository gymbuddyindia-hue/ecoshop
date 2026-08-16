"""Notification tests: who gets told, who does not, and the API around it."""

from __future__ import annotations

from decimal import Decimal
from unittest.mock import patch

from django.test import TestCase, TransactionTestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from apps.accounts.models import Role, User
from apps.catalogue.models import CatalogueItem, Section, Unit
from apps.listings.models import Listing, ListingStatus
from apps.orders.models import Address, PaymentMode, ServiceableArea
from apps.orders.services import create_order

from .models import Notification, NotificationKind, NotificationPreference
from .services import notify_order_placed, notify_order_released


class OrderNotificationFixture:
    """One customer buying from two different farmers, with two controllers
    watching, which is the case every branch below is a variation of."""

    def build_world(self):
        self.primary = User.objects.create_user(
            phone="9000000001", role=Role.PRIMARY_CONTROLLER, password="pass12", name="Officer"
        )
        self.secondary = User.objects.create_user(
            phone="9000000002", role=Role.SECONDARY_CONTROLLER, password="pass12", name="Clerk"
        )
        self.farmer_a = User.objects.create_user(
            phone="9000000003", role=Role.FARMER, password="pass12", name="Ravi"
        )
        self.farmer_b = User.objects.create_user(
            phone="9000000004", role=Role.FARMER, password="pass12", name="Suma"
        )
        self.customer = User.objects.create_customer(
            phone="9000000005", password="pass12", name="Asha"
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
        self.listing_a = self._listing(self.farmer_a, self.potato)
        self.listing_b = self._listing(self.farmer_b, self.tomato)
        self.address = Address.objects.create(
            customer=self.customer, label="Home", line="House 1",
            pincode="676301", phone="9000000005",
        )

    def _listing(self, seller, item, price="40.00", is_department=False):
        return Listing.objects.create(
            catalogue_item=item, seller=seller, unit=self.unit,
            proposed_price=Decimal(price), approved_price=Decimal(price),
            stock_qty=Decimal("100"), status=ListingStatus.LIVE,
            is_department=is_department,
            allow_home_delivery=True,
        )

    def place_order(self, listings=None):
        listings = listings or [self.listing_a, self.listing_b]
        return create_order(
            customer=self.customer,
            address=self.address,
            payment_mode=PaymentMode.COD_CASH,
            items=[{"listing": listing.id, "qty": Decimal("2")} for listing in listings],
        )


class NotifyOrderPlacedTests(OrderNotificationFixture, TestCase):
    """The fan-out itself, called directly so the transaction does not matter."""

    def setUp(self):
        self.build_world()

    def test_every_controller_is_told(self):
        order = self.place_order()
        notify_order_placed(order)
        recipients = set(
            Notification.objects.filter(kind=NotificationKind.ORDER_PLACED).values_list(
                "recipient_id", flat=True
            )
        )
        self.assertIn(self.primary.id, recipients)
        self.assertIn(self.secondary.id, recipients)

    def test_no_seller_is_told_when_the_order_arrives(self):
        """The office vets every order first, so a farmer hears nothing until a
        controller approves it."""
        order = self.place_order()
        notify_order_placed(order)
        recipients = set(Notification.objects.values_list("recipient_id", flat=True))
        self.assertNotIn(self.farmer_a.id, recipients)
        self.assertNotIn(self.farmer_b.id, recipients)

    def test_approval_is_what_tells_the_sellers(self):
        order = self.place_order()
        notify_order_placed(order)
        notify_order_released(order)
        recipients = set(Notification.objects.values_list("recipient_id", flat=True))
        self.assertIn(self.farmer_a.id, recipients)
        self.assertIn(self.farmer_b.id, recipients)

    def test_a_farmer_with_nothing_in_the_order_is_not_told(self):
        """A farmer must not learn about other people's sales."""
        outsider = User.objects.create_user(
            phone="9000000006", role=Role.FARMER, password="pass12", name="Nobody"
        )
        order = self.place_order(listings=[self.listing_a])
        notify_order_placed(order)
        notify_order_released(order)
        self.assertFalse(Notification.objects.filter(recipient=outsider).exists())

    def test_the_customer_is_not_told_about_their_own_order(self):
        """They just placed it; the confirmation screen already said so."""
        order = self.place_order()
        notify_order_placed(order)
        self.assertFalse(Notification.objects.filter(recipient=self.customer).exists())

    def test_seller_message_names_their_items_not_the_order_total(self):
        """A farmer is told what to prepare. What the whole order came to, across
        other farmers' produce, is not their business."""
        order = self.place_order()
        notify_order_released(order)
        note = Notification.objects.get(recipient=self.farmer_a)
        self.assertIn("Potato", note.body)
        self.assertNotIn("Tomato", note.body)
        self.assertNotIn(str(order.total), note.body)

    def test_controller_message_names_the_customer_and_total(self):
        order = self.place_order()
        notify_order_placed(order)
        note = Notification.objects.get(recipient=self.primary)
        self.assertIn("Asha", note.body)
        self.assertIn(str(order.total), note.body)

    def test_notification_links_to_the_order(self):
        order = self.place_order()
        notify_order_placed(order)
        self.assertEqual(Notification.objects.first().order_id, order.id)

    def test_opting_out_stops_the_notification(self):
        NotificationPreference.objects.create(user=self.farmer_a, order_placed=False)
        order = self.place_order()
        notify_order_released(order)
        self.assertFalse(Notification.objects.filter(recipient=self.farmer_a).exists())
        # Everyone else is unaffected.
        self.assertTrue(Notification.objects.filter(recipient=self.farmer_b).exists())

    def test_a_controller_can_opt_out_too(self):
        NotificationPreference.objects.create(user=self.secondary, order_placed=False)
        order = self.place_order()
        notify_order_placed(order)
        self.assertFalse(Notification.objects.filter(recipient=self.secondary).exists())
        self.assertTrue(Notification.objects.filter(recipient=self.primary).exists())

    def test_no_preference_row_means_notify(self):
        """Nobody has to opt in; a farmer who never opens settings still hears
        about their own sales."""
        self.assertFalse(NotificationPreference.objects.exists())
        order = self.place_order()
        notify_order_released(order)
        self.assertTrue(Notification.objects.filter(recipient=self.farmer_a).exists())

    def test_deactivated_seller_is_not_notified(self):
        self.farmer_a.is_active = False
        self.farmer_a.save(update_fields=["is_active"])
        order = self.place_order()
        notify_order_released(order)
        self.assertFalse(Notification.objects.filter(recipient=self.farmer_a).exists())

    def test_department_stock_still_notifies_the_office(self):
        """An order for the department's own produce is an order like any other,
        and the office hears about it the same way."""
        department = self._listing(self.primary, self.potato, is_department=True)
        order = self.place_order(listings=[department])
        notify_order_placed(order)
        notes = Notification.objects.filter(recipient=self.primary)
        self.assertEqual(notes.count(), 1)
        self.assertIn("New order", notes.get().title)

    def test_one_notification_each_however_many_items_a_seller_supplies(self):
        second_from_a = self._listing(self.farmer_a, self.tomato)
        order = self.place_order(listings=[self.listing_a, second_from_a])
        notify_order_released(order)
        self.assertEqual(Notification.objects.filter(recipient=self.farmer_a).count(), 1)

    def test_notifications_start_unread(self):
        order = self.place_order()
        notify_order_placed(order)
        self.assertTrue(Notification.objects.filter(read_at__isnull=True).exists())
        self.assertFalse(Notification.objects.filter(read_at__isnull=False).exists())


class CheckoutRaisesNotificationsTests(OrderNotificationFixture, TransactionTestCase):
    """The wiring into checkout. TransactionTestCase so on_commit really fires."""

    reset_sequences = True

    def setUp(self):
        # TransactionTestCase truncates the tables between tests and does not
        # restore rows created by data migrations, so the seeded section and
        # delivery area have to be put back before an order can be placed.
        Section.objects.get_or_create(
            slug="fruits-vegetables",
            defaults={"name_en": "Fruits and vegetables", "name_ml": "പഴം പച്ചക്കറി"},
        )
        ServiceableArea.objects.get_or_create(
            pincode="676301", defaults={"place_name": "Makkaraparamba", "is_active": True}
        )
        self.build_world()

    def test_placing_an_order_notifies_the_office_only(self):
        """The whole point of the change: no farmer is told until approval."""
        self.place_order()
        recipients = set(Notification.objects.values_list("recipient_id", flat=True))
        self.assertEqual(recipients, {self.primary.id, self.secondary.id})

    def test_a_failed_checkout_notifies_nobody(self):
        """The order rolls back, so on_commit never runs and nobody is told about
        a sale that did not happen."""
        self.listing_a.stock_qty = Decimal("1")
        self.listing_a.save(update_fields=["stock_qty"])
        with self.assertRaises(Exception):
            self.place_order(listings=[self.listing_a])
        self.assertEqual(Notification.objects.count(), 0)

    def test_a_notification_failure_does_not_lose_the_order(self):
        """The money is already taken by this point. A broken notification is a
        missed message, never a failed sale."""
        with patch(
            "apps.notifications.services.notify_order_placed",
            side_effect=RuntimeError("notification backend down"),
        ):
            order = self.place_order()
        self.assertIsNotNone(order.id)
        self.assertEqual(Notification.objects.count(), 0)


class NotificationApiTests(OrderNotificationFixture, APITestCase):
    def setUp(self):
        self.build_world()
        order = self.place_order()
        notify_order_placed(order)
        notify_order_released(order)
        self.farmer_note = Notification.objects.get(recipient=self.farmer_a)

    def test_a_user_sees_only_their_own(self):
        self.client.force_authenticate(self.farmer_a)
        resp = self.client.get(reverse("notifications:notification-list"))
        ids = [n["id"] for n in resp.data["results"]]
        self.assertEqual(ids, [self.farmer_note.id])

    def test_unread_count(self):
        self.client.force_authenticate(self.primary)
        resp = self.client.get(reverse("notifications:notification-unread-count"))
        self.assertEqual(resp.data["unread"], 1)

    def test_marking_one_read(self):
        self.client.force_authenticate(self.farmer_a)
        resp = self.client.post(
            reverse("notifications:notification-read", args=[self.farmer_note.id])
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.farmer_note.refresh_from_db()
        self.assertIsNotNone(self.farmer_note.read_at)

    def test_marking_read_twice_keeps_the_first_time(self):
        self.client.force_authenticate(self.farmer_a)
        url = reverse("notifications:notification-read", args=[self.farmer_note.id])
        self.client.post(url)
        self.farmer_note.refresh_from_db()
        first = self.farmer_note.read_at
        self.client.post(url)
        self.farmer_note.refresh_from_db()
        self.assertEqual(self.farmer_note.read_at, first)

    def test_cannot_mark_someone_elses_notification_read(self):
        self.client.force_authenticate(self.farmer_b)
        resp = self.client.post(
            reverse("notifications:notification-read", args=[self.farmer_note.id])
        )
        self.assertEqual(resp.status_code, status.HTTP_404_NOT_FOUND)

    def test_read_all(self):
        self.client.force_authenticate(self.primary)
        resp = self.client.post(reverse("notifications:notification-read-all"))
        self.assertEqual(resp.data["marked_read"], 1)
        count = self.client.get(reverse("notifications:notification-unread-count"))
        self.assertEqual(count.data["unread"], 0)

    def test_read_all_leaves_other_users_alone(self):
        self.client.force_authenticate(self.primary)
        self.client.post(reverse("notifications:notification-read-all"))
        self.farmer_note.refresh_from_db()
        self.assertIsNone(self.farmer_note.read_at)

    def test_anonymous_gets_nothing(self):
        resp = self.client.get(reverse("notifications:notification-list"))
        self.assertEqual(resp.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_notifications_cannot_be_created_through_the_api(self):
        """They are raised by events, never by a client."""
        self.client.force_authenticate(self.primary)
        resp = self.client.post(
            reverse("notifications:notification-list"),
            {"kind": "order_placed", "title": "Fake", "body": "Fake"},
        )
        self.assertEqual(resp.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)


class NotificationPreferenceApiTests(OrderNotificationFixture, APITestCase):
    def setUp(self):
        self.build_world()
        self.url = reverse("notifications:preferences")

    def test_defaults_to_on_without_a_saved_row(self):
        self.client.force_authenticate(self.farmer_a)
        resp = self.client.get(self.url)
        self.assertTrue(resp.data["order_placed"])

    def test_turning_it_off_and_back_on(self):
        self.client.force_authenticate(self.farmer_a)
        self.client.patch(self.url, {"order_placed": False})
        self.assertFalse(
            NotificationPreference.objects.get(user=self.farmer_a).order_placed
        )
        self.client.patch(self.url, {"order_placed": True})
        self.assertTrue(
            NotificationPreference.objects.get(user=self.farmer_a).order_placed
        )

    def test_the_switch_actually_stops_notifications(self):
        """End to end: turn it off through the API, then place an order."""
        self.client.force_authenticate(self.farmer_a)
        self.client.patch(self.url, {"order_placed": False})
        order = self.place_order()
        notify_order_released(order)
        self.assertFalse(Notification.objects.filter(recipient=self.farmer_a).exists())

    def test_a_user_cannot_change_anyone_elses_settings(self):
        """There is no id in the URL: it is always the caller's own row."""
        self.client.force_authenticate(self.farmer_a)
        self.client.patch(self.url, {"order_placed": False})
        self.assertFalse(
            NotificationPreference.objects.filter(
                user=self.farmer_b, order_placed=False
            ).exists()
        )

    def test_anonymous_cannot_read_settings(self):
        resp = self.client.get(self.url)
        self.assertEqual(resp.status_code, status.HTTP_401_UNAUTHORIZED)
