"""Populate realistic demo data for manual testing / visual review.

Idempotent: safe to run repeatedly. Creates controllers, farmers, a customer,
units, catalogue items, listings (pending + live + a department listing), and one
completed+confirmed order so the ledger and reports have content.

    python manage.py seed_demo

All demo users share the password 'demo1234'.
"""

from __future__ import annotations

from decimal import Decimal

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.accounts.models import Role, User
from apps.catalogue.models import CatalogueItem, Section, Unit
from apps.listings.models import Listing, ListingStatus
from apps.orders.models import Address, PaymentMode
from apps.orders.services import create_order
from apps.ledger.services import record_payment_confirmed

PASSWORD = "demo1234"


class Command(BaseCommand):
    help = "Seed realistic demo data for manual testing."

    @transaction.atomic
    def handle(self, *args, **options):
        # Demo data includes controller accounts with a KNOWN password — running
        # this against a production database would install known admin logins.
        if not settings.DEBUG:
            raise CommandError(
                "seed_demo is for development only (it creates accounts with a "
                "publicly known password). Refusing to run with DJANGO_DEBUG=False."
            )
        primary = self._user("9000000001", Role.PRIMARY_CONTROLLER, "Primary Officer", staff=True)
        secondary = self._user("9000000002", Role.SECONDARY_CONTROLLER, "Secretary", staff=True)
        ravi = self._user("9000000010", Role.FARMER, "Ravi Kumar")
        suma = self._user("9000000011", Role.FARMER, "Suma Devi")
        asha = self._customer("9000000020", "Asha")

        kg, _ = Unit.objects.get_or_create(name="Kg", defaults={"created_by": primary})
        nos, _ = Unit.objects.get_or_create(name="Nos", defaults={"created_by": primary})

        veg = Section.objects.get(slug="fruits-vegetables")
        value_added = Section.objects.get(slug="value-added")
        inputs = Section.objects.get(slug="inputs-micronutrients")

        potato = self._item(veg, "Potato", "ഉരുളക്കിഴങ്ങ്", kg, primary)
        tomato = self._item(veg, "Tomato", "തക്കാളി", kg, primary)
        honey = self._item(value_added, "Forest Honey", "കാട്ടുതേൻ", nos, primary)
        urea = self._item(inputs, "Urea", "യൂറിയ", kg, primary)

        # Farmer listings: one live, one pending (awaiting approval).
        live = self._listing(potato, ravi, "40.00", "40.00", "100", ListingStatus.LIVE)
        # A second farmer selling the SAME item at a different price, so the
        # inventory view shows a multi-seller breakdown and a meaningful average.
        self._listing(potato, suma, "45.00", "45.00", "60", ListingStatus.LIVE)
        self._listing(tomato, suma, "30.00", None, "50", ListingStatus.PENDING)
        self._listing(honey, ravi, "250.00", "250.00", "20", ListingStatus.LIVE)
        # Department listing (100% department commission).
        self._listing(urea, secondary, "350.00", "350.00", "200", ListingStatus.LIVE, department=True)

        # A completed, confirmed order so the ledger/report has data.
        if not asha.orders.exists():
            address, _ = Address.objects.get_or_create(
                customer=asha, label="Home",
                defaults={"line": "House 12, Makkaraparamba", "pincode": "676301", "phone": asha.phone},
            )
            order = create_order(
                customer=asha, address=address, payment_mode=PaymentMode.COD_CASH,
                items=[{"listing": live.id, "qty": Decimal("3")}],
            )
            record_payment_confirmed(order, payment_ref="demo_cash")

        self.stdout.write(self.style.SUCCESS(
            "Demo data ready. Log in at /admin/ or the API as 9000000001 (primary) "
            f"/ {PASSWORD}. Farmers: 9000000010, 9000000011. Customer: 9000000020."
        ))

    # --- helpers ---
    def _user(self, phone, role, name, staff=False):
        user, created = User.objects.get_or_create(
            phone=phone, defaults={"role": role, "name": name, "is_staff": staff}
        )
        if created:
            user.set_password(PASSWORD)
            user.save()
        return user

    def _customer(self, phone, name):
        user, created = User.objects.get_or_create(
            phone=phone, defaults={"role": Role.CUSTOMER, "name": name}
        )
        if created:
            user.set_password(PASSWORD)
            user.save()
        return user

    def _item(self, section, name_en, name_ml, unit, creator):
        item, _ = CatalogueItem.objects.get_or_create(
            section=section, name_en=name_en,
            defaults={"name_ml": name_ml, "default_unit": unit, "created_by": creator},
        )
        return item

    def _listing(self, item, seller, proposed, approved, stock, status, department=False):
        listing, created = Listing.objects.get_or_create(
            catalogue_item=item, seller=seller, status=status,
            defaults={
                "unit": item.default_unit,
                "proposed_price": Decimal(proposed),
                "approved_price": Decimal(approved) if approved else None,
                "stock_qty": Decimal(stock),
                "is_department": department,
            },
        )
        return listing
