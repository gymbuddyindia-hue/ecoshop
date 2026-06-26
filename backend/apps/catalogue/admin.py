from django.contrib import admin

from .models import CatalogueItem, Section, Unit


@admin.register(Section)
class SectionAdmin(admin.ModelAdmin):
    list_display = ["name_en", "name_ml", "slug", "farmer_allowed", "order_index"]
    list_editable = ["farmer_allowed", "order_index"]


@admin.register(Unit)
class UnitAdmin(admin.ModelAdmin):
    list_display = ["name", "is_active", "created_by", "created_at"]
    list_filter = ["is_active"]
    search_fields = ["name"]


@admin.register(CatalogueItem)
class CatalogueItemAdmin(admin.ModelAdmin):
    list_display = ["name_en", "name_ml", "section", "default_unit", "is_active"]
    list_filter = ["section", "is_active"]
    search_fields = ["name_en", "name_ml"]
