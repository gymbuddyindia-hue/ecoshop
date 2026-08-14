"""User and role model.

Per blueprint §2/§4 (revised): a single User table, role-gated. Everyone — including
customers — signs up and logs in with a **mobile number + password**. No OTP, no
email: the mobile number is the user id, chosen for ease of use in Makkaraparamba.
Forgotten passwords are reset by a controller from the dashboard.
"""

from __future__ import annotations

from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models


class Role(models.TextChoices):
    PRIMARY_CONTROLLER = "primary", "Primary Controller"
    SECONDARY_CONTROLLER = "secondary", "Secondary Controller"
    FARMER = "farmer", "Farmer"
    CUSTOMER = "customer", "Customer"


CONTROLLER_ROLES = {Role.PRIMARY_CONTROLLER, Role.SECONDARY_CONTROLLER}


class UserManager(BaseUserManager):
    """Phone-number based manager."""

    use_in_migrations = True

    def _create(self, phone: str, role: str, password: str | None, **extra):
        if not phone:
            raise ValueError("Users must have a phone number.")
        user = self.model(phone=phone, role=role, **extra)
        if password is None:
            # Only used for edge cases (e.g. admin pre-creating an account to be
            # set later); normal signup always supplies a password.
            user.set_unusable_password()
        else:
            user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, phone: str, role: str, password: str | None = None, **extra):
        extra.setdefault("is_staff", False)
        extra.setdefault("is_superuser", False)
        return self._create(phone, role, password, **extra)

    def create_customer(self, phone: str, password: str, **extra):
        """Self-service customer signup: mobile number + password (no OTP)."""
        return self.create_user(phone, role=Role.CUSTOMER, password=password, **extra)

    def create_superuser(self, phone: str, password: str, **extra):
        extra.setdefault("is_staff", True)
        extra.setdefault("is_superuser", True)
        extra.setdefault("role", Role.PRIMARY_CONTROLLER)
        if extra.get("is_staff") is not True:
            raise ValueError("Superuser must have is_staff=True.")
        if extra.get("is_superuser") is not True:
            raise ValueError("Superuser must have is_superuser=True.")
        return self._create(phone, password=password, **extra)


class User(AbstractBaseUser, PermissionsMixin):
    phone = models.CharField(max_length=20, unique=True)
    name = models.CharField(max_length=150, blank=True)
    role = models.CharField(max_length=20, choices=Role.choices)

    is_active = models.BooleanField(default=True)
    # is_staff gates Django admin access; only controllers should get it.
    is_staff = models.BooleanField(default=False)
    # An account used to try the app out, not a member of the public. Orders it
    # places are marked as tests when they are created and are kept out of every
    # money report, so trying the app never moves a rupee in the department's
    # accounts. Controllers set this from the Customers page.
    is_test_account = models.BooleanField(
        "Test account (orders excluded from all money reports)", default=False
    )

    # --- Where a seller collects from (farmers only) --------------------
    # Delivery used to be priced from the customer's pincode alone, which
    # quietly assumed every seller was the department's own store. A farmer is
    # not: two farmers selling the same vegetable to the same customer can be
    # 2 km and 30 km away. Pricing that fairly needs to know where the farmer is.
    #
    # Blank for customers and controllers, and blank for farmers added before
    # this existed. Checkout falls back to the department's own pincode terms
    # when it is not set, so an unfilled farmer behaves exactly as before.
    pickup_address = models.CharField(
        "Pickup address (farmers)", max_length=255, blank=True
    )
    pickup_pincode = models.CharField(
        "Pickup pincode (farmers)", max_length=10, blank=True
    )

    created_at = models.DateTimeField(auto_now_add=True)

    objects = UserManager()

    USERNAME_FIELD = "phone"
    REQUIRED_FIELDS = ["role"]

    class Meta:
        indexes = [models.Index(fields=["role"])]

    def __str__(self) -> str:
        return f"{self.name or self.phone} ({self.get_role_display()})"

    # --- Role helpers (used by permission classes, §3) ---
    @property
    def is_primary_controller(self) -> bool:
        return self.role == Role.PRIMARY_CONTROLLER

    @property
    def is_secondary_controller(self) -> bool:
        return self.role == Role.SECONDARY_CONTROLLER

    @property
    def is_controller(self) -> bool:
        return self.role in CONTROLLER_ROLES

    @property
    def is_farmer(self) -> bool:
        return self.role == Role.FARMER

    @property
    def is_customer(self) -> bool:
        return self.role == Role.CUSTOMER
