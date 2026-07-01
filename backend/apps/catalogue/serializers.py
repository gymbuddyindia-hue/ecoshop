"""Serializers for the catalogue domain."""

from __future__ import annotations

from rest_framework import serializers

from .models import CatalogueItem, Section, Unit


class SectionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Section
        fields = ["id", "slug", "name_ml", "name_en", "farmer_allowed", "order_index"]
        read_only_fields = fields


class UnitSerializer(serializers.ModelSerializer):
    class Meta:
        model = Unit
        fields = ["id", "name", "is_active", "created_by", "created_at"]
        read_only_fields = ["id", "created_by", "created_at"]


class CatalogueItemSerializer(serializers.ModelSerializer):
    section_name = serializers.CharField(source="section.name_en", read_only=True)
    default_unit_name = serializers.CharField(source="default_unit.name", read_only=True)

    class Meta:
        model = CatalogueItem
        fields = [
            "id",
            "section",
            "section_name",
            "name_ml",
            "name_en",
            "default_unit",
            "default_unit_name",
            "is_active",
            "created_by",
            "created_at",
        ]
        read_only_fields = ["id", "section_name", "default_unit_name", "created_by", "created_at"]
