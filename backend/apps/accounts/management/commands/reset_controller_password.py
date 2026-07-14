"""Reset an existing controller's dashboard password.

Neither create_controller nor bootstrap_controller will touch an account that
already exists, so this is the production-safe way to recover a controller who
is locked out (wrong/forgotten password) without dropping to a shell one-liner.

    python manage.py reset_controller_password --phone 9000000001
    python manage.py reset_controller_password --phone 9000000001 --password "new-secret"

Prompts for the new password (hidden) unless --password is given.
"""

from __future__ import annotations

from getpass import getpass

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError

from apps.accounts.models import CONTROLLER_ROLES, User
from apps.accounts.validators import normalize_phone


class Command(BaseCommand):
    help = "Reset the password of an existing controller (dashboard) account."

    def add_arguments(self, parser):
        parser.add_argument("--phone", required=True, help="Mobile number (login id).")
        parser.add_argument("--password", help="New password; prompted securely if omitted.")

    def handle(self, *args, **options):
        try:
            phone = normalize_phone(options["phone"])
        except ValidationError as exc:
            raise CommandError("; ".join(exc.messages))

        try:
            user = User.objects.get(phone=phone)
        except User.DoesNotExist:
            raise CommandError(
                f"No user with phone {phone}. Use create_controller to make one."
            )

        if user.role not in CONTROLLER_ROLES:
            raise CommandError(
                f"{phone} is a {user.get_role_display()}, not a controller; refusing to reset."
            )

        password = options.get("password") or getpass("New password: ")
        if len(password) < 6:
            raise CommandError("Password must be at least 6 characters.")

        user.set_password(password)
        user.save(update_fields=["password"])
        # Old password assumed compromised: sign out any other logged-in devices.
        from apps.accounts.sessions import revoke_all_sessions

        revoked = revoke_all_sessions(user)
        self.stdout.write(
            self.style.SUCCESS(
                f"Reset password for {user.get_role_display()} {user.name or user.phone}. "
                f"Signed out {revoked} active session(s). "
                "They can sign in to the dashboard with the new password."
            )
        )
