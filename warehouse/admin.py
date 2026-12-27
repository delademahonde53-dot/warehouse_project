from django.contrib import admin
from .models import (
    Category, Supplier, Product, Stock, Operation,
    OperationItem, OperationHistory, Notification, SupplyRequest
)


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug")
    prepopulated_fields = {"slug": ("name",)}
    search_fields = ("name",)


@admin.register(Supplier)
class SupplierAdmin(admin.ModelAdmin):
    list_display = ("name", "contact_person", "phone", "email")
    search_fields = ("name", "contact_person")


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("sku", "name", "category", "price", "min_stock")
    list_filter = ("category", "supplier")
    search_fields = ("name", "sku")


@admin.register(Stock)
class StockAdmin(admin.ModelAdmin):
    list_display = ("product", "quantity", "updated_at")
    search_fields = ("product__name", "product__sku")


class OperationItemInline(admin.TabularInline):
    model = OperationItem
    extra = 1


@admin.register(Operation)
class OperationAdmin(admin.ModelAdmin):
    list_display = ("id", "type", "status", "supplier", "created_by", "created_at")
    list_filter = ("type", "status")
    search_fields = ("comment",)
    inlines = [OperationItemInline]


@admin.register(OperationHistory)
class OperationHistoryAdmin(admin.ModelAdmin):
    list_display = ("operation", "old_status", "new_status", "changed_by", "changed_at")


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ("user", "message", "is_read", "created_at")
    list_filter = ("is_read",)


@admin.register(SupplyRequest)
class SupplyRequestAdmin(admin.ModelAdmin):
    list_display = ("id", "supplier", "product", "quantity", "status")
    list_filter = ("status",)
