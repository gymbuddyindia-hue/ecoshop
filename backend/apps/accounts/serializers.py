"""Serializers for auth and user profile."""

from __future__ import annotations

import os
from datetime import timedelta

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from .models import Role, User
from .validators import normalize_phone, sanitize_name


class UserSerializer(serializers.ModelSerializer):
    """Public view of a user (the `me` endpoint)."""

    role_display = serializers.CharField(source="get_role_display", read_only=True)

    class Meta:
        model = User
        fields = ["id", "phone", "name", "role", "role_display", "is_active"]
        read_only_fields = fields


class FarmerSerializer(serializers.ModelSerializer):
    """Read view of a farmer or customer for the controllers' management screen."""

    class Meta:
        model = User
        fields = [
            "id", "phone", "name", "is_active", "is_test_account",
            # Where this farmer collects from. Delivery on their produce is
            # priced from how far this is from the customer, so a blank one
            # quietly falls back to the department's own pincode terms.
            "pickup_address", "pickup_pincode",
            "created_at",
        ]
        read_only_fields = fields


class FarmerWriteSerializer(serializers.Serializer):
    """Create or edit a farmer. On create, phone + password are required; on edit
    (partial), only name and is_active may change (phone is an identity, not editable).
    """

    phone = serializers.CharField(max_length=20, required=False)
    name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    password = serializers.CharField(write_only=True, min_length=6, required=False)
    is_active = serializers.BooleanField(required=False)
    # Marks an account the office uses to try the app. Orders it places from now
    # on are recorded as tests and stay out of every money report.
    is_test_account = serializers.BooleanField(required=False)
    # Set by a controller from the Farmers page; the farmer never types it.
    pickup_address = serializers.CharField(
        max_length=255, required=False, allow_blank=True
    )
    pickup_pincode = serializers.CharField(
        max_length=10, required=False, allow_blank=True
    )

    def validate_phone(self, value: str) -> str:
        try:
            phone = normalize_phone(value)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.messages)
        existing = User.objects.filter(phone=phone)
        if self.instance:
            existing = existing.exclude(pk=self.instance.pk)
        if existing.exists():
            raise serializers.ValidationError("This mobile number is already registered.")
        return phone

    def validate_password(self, value: str) -> str:
        try:
            validate_password(value)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.messages)
        return value

    def validate_name(self, value: str) -> str:
        return sanitize_name(value)

    def create(self, validated_data) -> User:
        if not validated_data.get("phone"):
            raise serializers.ValidationError({"phone": "Mobile number is required."})
        if not validated_data.get("password"):
            raise serializers.ValidationError({"password": "A password is required."})
        return User.objects.create_user(
            phone=validated_data["phone"],
            role=Role.FARMER,
            password=validated_data["password"],
            name=validated_data.get("name", ""),
            pickup_address=validated_data.get("pickup_address", ""),
            pickup_pincode=validated_data.get("pickup_pincode", ""),
        )

    def update(self, instance: User, validated_data) -> User:
        # The password is not changed here (reset has its own endpoint). The
        # mobile number can be, because the office genuinely has to correct one
        # sometimes, and it is guarded by the Primary Controller in the view.
        instance.name = validated_data.get("name", instance.name)
        if "phone" in validated_data:
            instance.phone = validated_data["phone"]
        if "is_active" in validated_data:
            instance.is_active = validated_data["is_active"]
        if "is_test_account" in validated_data:
            instance.is_test_account = validated_data["is_test_account"]
        for field in ("pickup_address", "pickup_pincode"):
            if field in validated_data:
                setattr(instance, field, validated_data[field])
        instance.save(
            update_fields=[
                "name", "phone", "is_active", "is_test_account",
                "pickup_address", "pickup_pincode",
            ]
        )
        return instance

    def to_representation(self, instance: User):
        return FarmerSerializer(instance).data


class ControllerSerializer(serializers.ModelSerializer):
    """Read view of a controller for the primary controller's management screen."""

    role_display = serializers.CharField(source="get_role_display", read_only=True)

    class Meta:
        model = User
        fields = ["id", "phone", "name", "role", "role_display", "is_active", "created_at"]
        read_only_fields = fields


class ControllerWriteSerializer(serializers.Serializer):
    """Create or edit a controller (primary-only). On create, phone + password +
    role are required; on edit, only name / is_active change."""

    CONTROLLER_ROLES = {Role.PRIMARY_CONTROLLER, Role.SECONDARY_CONTROLLER}

    phone = serializers.CharField(max_length=20, required=False)
    name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    password = serializers.CharField(write_only=True, min_length=6, max_length=128, required=False)
    role = serializers.ChoiceField(choices=list(CONTROLLER_ROLES), required=False)
    is_active = serializers.BooleanField(required=False)

    def validate_phone(self, value: str) -> str:
        try:
            phone = normalize_phone(value)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.messages)
        existing = User.objects.filter(phone=phone)
        if self.instance:
            existing = existing.exclude(pk=self.instance.pk)
        if existing.exists():
            raise serializers.ValidationError("This mobile number is already registered.")
        return phone

    def validate_name(self, value: str) -> str:
        return sanitize_name(value)

    def validate_password(self, value: str) -> str:
        try:
            validate_password(value)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.messages)
        return value

    def create(self, validated_data) -> User:
        if not validated_data.get("phone"):
            raise serializers.ValidationError({"phone": "Mobile number is required."})
        if not validated_data.get("password"):
            raise serializers.ValidationError({"password": "A password is required."})
        return User.objects.create_user(
            phone=validated_data["phone"],
            role=validated_data.get("role", Role.SECONDARY_CONTROLLER),
            password=validated_data["password"],
            name=validated_data.get("name", ""),
            is_staff=True,
        )

    def update(self, instance: User, validated_data) -> User:
        instance.name = validated_data.get("name", instance.name)

        fields = ["name"]
        if "is_active" in validated_data:
            instance.is_active = validated_data["is_active"]
            fields.append("is_active")
        if "role" in validated_data:
            instance.role = validated_data["role"]
            fields.append("role")

        instance.save(update_fields=fields)
        return instance

    def validate(self, attrs):
        """Never let the office lock itself out of its own decisions.

        A handful of corrections can only be made by a Primary Controller:
        writing an order off, undoing a delivery, removing a farmer or a
        pincode, changing a delivery charge. With no active Primary Controller
        left, none of those can ever happen again, and no one can appoint a
        replacement either, because appointing one is itself Primary-only.

        So the last active Primary Controller cannot be demoted or switched
        off. Appoint the replacement first, then step down.
        """
        if self.instance is None or not self.instance.is_primary_controller:
            return attrs

        losing_primary = (
            attrs.get("role") not in (None, Role.PRIMARY_CONTROLLER)
            or attrs.get("is_active") is False
        )
        if not losing_primary:
            return attrs

        others = User.objects.filter(
            role=Role.PRIMARY_CONTROLLER, is_active=True
        ).exclude(pk=self.instance.pk)
        if not others.exists():
            raise serializers.ValidationError(
                "This is the only Primary Controller. Make somebody else a "
                "Primary Controller first, or nobody will be able to approve "
                "write-offs, delivery corrections or charge changes."
            )
        return attrs

    def to_representation(self, instance: User):
        return ControllerSerializer(instance).data


class ProfileUpdateSerializer(serializers.Serializer):
    """What a signed-in user may change about themselves.

    Name only. The mobile number is the account identity: it is how a customer
    signs in, how the office finds a farmer, and what a deliverer rings. Letting
    someone retype it in the app would silently change their own login and break
    the office's record of who they are, so a number change goes through a
    controller on the Farmers or Customers page instead.
    """

    name = serializers.CharField(max_length=150, allow_blank=True)

    def validate_name(self, value: str) -> str:
        return sanitize_name(value)

    def update(self, instance: User, validated_data) -> User:
        instance.name = validated_data["name"]
        instance.save(update_fields=["name"])
        return instance

    def to_representation(self, instance: User):
        return UserSerializer(instance).data


class ChangePasswordSerializer(serializers.Serializer):
    """A user changing their own password.

    The current password is required: an unattended unlocked phone should not be
    enough to lock the real owner out of their account.
    """

    current_password = serializers.CharField(write_only=True)
    new_password = serializers.CharField(write_only=True, min_length=6, max_length=128)

    def validate_current_password(self, value: str) -> str:
        if not self.context["request"].user.check_password(value):
            raise serializers.ValidationError("That is not your current password.")
        return value

    def validate_new_password(self, value: str) -> str:
        try:
            validate_password(value, user=self.context["request"].user)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.messages)
        return value

    def validate(self, attrs):
        if attrs["current_password"] == attrs["new_password"]:
            raise serializers.ValidationError(
                {"new_password": "The new password must be different from the old one."}
            )
        return attrs


class SetPasswordSerializer(serializers.Serializer):
    """Department-assisted password reset (no OTP/email): a controller sets a new
    password for a farmer who has forgotten theirs."""

    password = serializers.CharField(write_only=True, min_length=6)

    def validate_password(self, value: str) -> str:
        try:
            validate_password(value)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.messages)
        return value


class CustomerSignupSerializer(serializers.Serializer):
    """Self-service customer registration: mobile number + password, no OTP.

    Server-side validation runs regardless of any client checks: phone is
    normalised/validated, the name is sanitised (HTML/control/markup characters
    stripped, length capped), and the password goes through Django's validators.
    """

    phone = serializers.CharField(max_length=20)
    name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    password = serializers.CharField(write_only=True, min_length=6, max_length=128)

    def validate_phone(self, value: str) -> str:
        try:
            phone = normalize_phone(value)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.messages)
        if User.objects.filter(phone=phone).exists():
            # Deliberately does not confirm that an account exists (no
            # enumeration on the public endpoint) — but still points an
            # already-registered user at the fix.
            raise serializers.ValidationError(
                "Could not create the account. If you have registered before, "
                "please sign in with this number instead."
            )
        return phone

    def validate_name(self, value: str) -> str:
        return sanitize_name(value)

    def validate_password(self, value: str) -> str:
        try:
            validate_password(value)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.messages)
        return value

    def create(self, validated_data) -> User:
        return User.objects.create_customer(
            phone=validated_data["phone"],
            password=validated_data["password"],
            name=validated_data.get("name", ""),
        )

    def to_representation(self, instance: User):
        return UserSerializer(instance).data


class SharedDeviceTokenSerializer(TokenObtainPairSerializer):
    """Sign in, with the option to say this phone is not yours.

    Phones get shared and borrowed here, and a session normally lasts a month
    so that nobody is locked out of an app they use twice a week. Those two
    facts fight each other: the same setting that stops a farmer being signed
    out is the one that leaves them signed in on a neighbour's handset.

    So the person signing in gets to say which situation they are in. Ticking
    the box shortens their session to a few hours, which is long enough to
    finish what they came to do and short enough that a forgotten sign-out
    stops mattering by evening.

    Signing out is still the reliable answer, and the screen says so. This is
    for the times somebody forgets.
    """

    SHARED_DEVICE_LIFETIME = timedelta(
        hours=int(os.getenv("DJANGO_SHARED_DEVICE_HOURS", "8"))
    )

    shared_device = serializers.BooleanField(required=False, default=False)

    def validate(self, attrs):
        shared = attrs.pop("shared_device", False)
        data = super().validate(attrs)
        if not shared:
            return data

        # Re-issue the refresh token with a short life. The access token is
        # already short, so the refresh is the one that decides how long this
        # phone stays signed in.
        refresh = self.get_token(self.user)
        refresh.set_exp(lifetime=self.SHARED_DEVICE_LIFETIME)
        data["refresh"] = str(refresh)
        data["access"] = str(refresh.access_token)
        return data
