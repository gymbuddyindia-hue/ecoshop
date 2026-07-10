"""Create a controller (dashboard) account — the production-safe way to make the
first login after deploy, since seed_demo is dev-only.

    python manage.py create_controller --phone 9000000001 --name "Primary Officer"
    python manage.py create_controller --phone 9000000002 --name "Secretary" --secondary

Prompts for the password (hidden) unless --password is given. Primary by default;
pass --secondary for a secondary controller.
"""

from __future__ import annotations

from getpass import getpass

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError

from apps.accounts.models import Role, User
from apps.accounts.validators import normalize_phone


class Command(BaseCommand):
    help = "Create a primary or secondary controller (dashboard) account."

    def add_arguments(self, parser):
        parser.add_argument("--phone", required=True, help="Mobile number (login id).")
        parser.add_argument("--name", default="", help="Display name.")
        parser.add_argument("--password", help="Password; prompted securely if omitted.")
        parser.add_argument(
            "--secondary",
            action="store_true",
            help="Create a secondary controller (default is primary).",
        )

    def handle(self, *args, **options):
        try:
            phone = normalize_phone(options["phone"])
        except ValidationError as exc:
            raise CommandError("; ".join(exc.messages))

        if User.objects.filter(phone=phone).exists():
            raise CommandError(f"A user with phone {phone} already exists.")

        password = options.get("password") or getpass("Password: ")
        if len(password) < 6:
            raise CommandError("Password must be at least 6 characters.")

        role = Role.SECONDARY_CONTROLLER if options["secondary"] else Role.PRIMARY_CONTROLLER
        user = User.objects.create_user(
            phone=phone,
            role=role,
            password=password,
            name=options["name"],
            is_staff=True,  # controllers may also use the Django admin
        )
        self.stdout.write(
            self.style.SUCCESS(
                f"Created {user.get_role_display()} {user.name or user.phone}. "
                "They can now sign in to the dashboard."
            )
        )
