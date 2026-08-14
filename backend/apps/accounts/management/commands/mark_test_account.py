"""Mark (or unmark) an account as a test account.

Orders placed by a test account are recorded as tests and stay out of the
ledger, the reports and the farmer payout sheet, so trying the app never moves a
rupee in the department's accounts.

    python manage.py mark_test_account 9562876025
    python manage.py mark_test_account 9562876025 --off

Controllers can do the same from the Customers page; this exists for setting it
up before anyone has signed in to the dashboard.
"""

from __future__ import annotations

from django.core.management.base import BaseCommand, CommandError

from apps.accounts.models import User
from apps.accounts.validators import normalize_phone


class Command(BaseCommand):
    help = "Mark an account as a test account (its orders are excluded from money reports)."

    def add_arguments(self, parser):
        parser.add_argument("phone", help="Mobile number of the account.")
        parser.add_argument(
            "--off",
            action="store_true",
            help="Treat the account as a real one again.",
        )

    def handle(self, *args, **options):
        try:
            phone = normalize_phone(options["phone"])
        except Exception as exc:
            raise CommandError(f"That is not a usable mobile number: {exc}")

        try:
            user = User.objects.get(phone=phone)
        except User.DoesNotExist:
            raise CommandError(
                f"No account with the number {phone}. Sign up first, then run this again."
            )

        user.is_test_account = not options["off"]
        user.save(update_fields=["is_test_account"])

        state = "a test account" if user.is_test_account else "a real account"
        self.stdout.write(
            self.style.SUCCESS(f"{user.name or user.phone} is now {state}.")
        )
        if user.is_test_account:
            self.stdout.write(
                "Orders it places from now on are excluded from every money report. "
                "Orders it placed earlier are not changed by this."
            )
