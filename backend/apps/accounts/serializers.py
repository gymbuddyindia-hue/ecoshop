"""Serializers for auth and user profile."""

from __future__ import annotations

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from .models import Role, User
from .validators import normalize_phone


class UserSerializer(serializers.ModelSerializer):
    """Public view of a user (the `me` endpoint)."""

    role_display = serializers.CharField(source="get_role_display", read_only=True)

    class Meta:
        model = User
        fields = ["id", "phone", "name", "role", "role_display", "is_active"]
        read_only_fields = fields


class CustomerSignupSerializer(serializers.Serializer):
    """Self-service customer registration: mobile number + password, no OTP."""

    phone = serializers.CharField(max_length=20)
    name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    password = serializers.CharField(write_only=True, min_length=6)

    def validate_phone(self, value: str) -> str:
        try:
            phone = normalize_phone(value)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.messages)
        if User.objects.filter(phone=phone).exists():
            raise serializers.ValidationError(
                "An account with this mobile number already exists."
            )
        return phone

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
