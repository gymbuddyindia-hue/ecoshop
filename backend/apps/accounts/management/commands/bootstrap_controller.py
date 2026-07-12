"""Create the first controller from environment variables during deploy.

Runs on every deploy (called from build.sh) but does nothing unless
BOOTSTRAP_CONTROLLER_PHONE and BOOTSTRAP_CONTROLLER_PASSWORD are set AND that
account does not already exist. This is the free-tier-friendly way to make the
first dashboard login when a Shell/one-off job isn't available.

The password is read from the environment (never passed on the command line or
printed), so it does not leak into build logs. Safe to leave the env vars in
place — once the account exists this is a no-op; it never resets a password.

    BOOTSTRAP_CONTROLLER_PHONE=9000000001
    BOOTSTRAP_CONTROLLER_PASSWORD=<strong password>
    BOOTSTRAP_CONTROLLER_NAME=Primary Officer   # optional

Password recovery without a Shell (free tier): set BOOTSTRAP_CONTROLLER_RESET=1
and redeploy. On that deploy, if the controller already exists its password is
reset to BOOTSTRAP_CONTROLLER_PASSWORD. REMOVE the env var afterwards, or every
future deploy will overwrite the password again.
"""

from __future__ import annotations

import os

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand

from apps.accounts.models import Role, User
from apps.accounts.validators import normalize_phone


class Command(BaseCommand):
    help = "Create the initial controller from BOOTSTRAP_CONTROLLER_* env vars (idempotent)."

    def handle(self, *args, **options):
        raw_phone = os.getenv("BOOTSTRAP_CONTROLLER_PHONE", "").strip()
        password = os.getenv("BOOTSTRAP_CONTROLLER_PASSWORD", "")
        name = os.getenv("BOOTSTRAP_CONTROLLER_NAME", "Primary Officer").strip()

        if not raw_phone or not password:
            self.stdout.write("bootstrap_controller: env not set, skipping.")
            return

        try:
            phone = normalize_phone(raw_phone)
        except ValidationError as exc:
            # Don't fail the deploy over a misconfigured bootstrap value.
            self.stderr.write(f"bootstrap_controller: invalid phone ({'; '.join(exc.messages)}).")
            return

        if len(password) < 6:
            self.stderr.write("bootstrap_controller: password too short (min 6), skipping.")
            return

        reset = os.getenv("BOOTSTRAP_CONTROLLER_RESET", "").strip().lower() in {"1", "true", "yes"}

        existing = User.objects.filter(phone=phone).first()
        if existing is not None:
            if not reset:
                self.stdout.write(f"bootstrap_controller: {phone} already exists, skipping.")
                return
            existing.set_password(password)
            existing.save(update_fields=["password"])
            self.stdout.write(
                self.style.SUCCESS(
                    f"bootstrap_controller: reset password for existing controller {phone}. "
                    "Remove BOOTSTRAP_CONTROLLER_RESET so future deploys stop overwriting it."
                )
            )
            return

        User.objects.create_user(
            phone=phone,
            role=Role.PRIMARY_CONTROLLER,
            password=password,
            name=name,
            is_staff=True,
        )
        self.stdout.write(
            self.style.SUCCESS(f"bootstrap_controller: created primary controller {phone}.")
        )
