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

        if User.objects.filter(phone=phone).exists():
            self.stdout.write(f"bootstrap_controller: {phone} already exists, skipping.")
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
