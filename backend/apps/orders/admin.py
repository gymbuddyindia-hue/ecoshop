from django.contrib import admin

from .models import Address, Fulfilment, Order, OrderItem


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0


class FulfilmentInline(admin.TabularInline):
    model = Fulfilment
    extra = 0


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ["id", "customer", "payment_mode", "payment_status", "total", "created_at"]
    list_filter = ["payment_mode", "payment_status"]
    inlines = [FulfilmentInline]


@admin.register(Fulfilment)
class FulfilmentAdmin(admin.ModelAdmin):
    list_display = ["id", "order", "seller", "delivery_status", "assigned_to"]
    list_filter = ["delivery_status"]
    inlines = [OrderItemInline]


admin.site.register(Address)
