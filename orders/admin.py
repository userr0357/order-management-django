from django.contrib import admin, messages
from django.core.exceptions import ValidationError

from .models import FINAL_STATUSES, Order


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "customer",
        "item",
        "quantity",
        "unit_price",
        "total_amount",
        "status",
        "created_at",
    )
    list_filter = ("status", "created_at")
    search_fields = ("customer", "item")
    readonly_fields = ("total_amount", "created_at", "updated_at")
    ordering = ("created_at", "id")

    def get_readonly_fields(self, request, obj=None):
        if obj is None:
            return ("status", "total_amount", "created_at", "updated_at")
        if obj.status in FINAL_STATUSES:
            return (
                "customer",
                "item",
                "quantity",
                "unit_price",
                "total_amount",
                "status",
                "created_at",
                "updated_at",
            )
        return ("total_amount", "created_at", "updated_at")

    def has_change_permission(self, request, obj=None):
        if obj is not None and obj.status in FINAL_STATUSES:
            return False
        return super().has_change_permission(request, obj)

    def has_delete_permission(self, request, obj=None):
        if obj is not None and obj.status in FINAL_STATUSES:
            return False
        return super().has_delete_permission(request, obj)

    def save_model(self, request, obj, form, change):
        try:
            super().save_model(request, obj, form, change)
        except ValidationError as exc:
            messages.error(request, "; ".join(exc.messages))
