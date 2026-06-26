from django.contrib import admin

from .models import Listing, ListingPhoto


class ListingPhotoInline(admin.TabularInline):
    model = ListingPhoto
    extra = 0


@admin.register(Listing)
class ListingAdmin(admin.ModelAdmin):
    list_display = [
        "catalogue_item",
        "seller",
        "is_department",
        "status",
        "proposed_price",
        "approved_price",
        "stock_qty",
        "created_at",
    ]
    list_filter = ["status", "is_department", "catalogue_item__section"]
    search_fields = ["catalogue_item__name_en", "seller__phone", "seller__name"]
    inlines = [ListingPhotoInline]
