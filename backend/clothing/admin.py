import csv

from django.contrib import admin
from django.http import HttpResponse
from django.utils.html import format_html

from .models import (Brand, BusinessFAQ, Cart, CartItem, ChatMessage, ClothingCategory, Conversation,
                     Customer, CustomerOrder, HandoffRequest, OrderItem, Product, ProductVariant,
                     ReturnRequest, SizeChart)


@admin.action(description="Export selected rows to CSV")
def export_csv(modeladmin, request, queryset):
    meta = modeladmin.model._meta
    resp = HttpResponse(content_type="text/csv")
    resp["Content-Disposition"] = f"attachment; filename={meta.model_name}.csv"
    w = csv.writer(resp)
    fields = [f.name for f in meta.fields]
    w.writerow(fields)
    for obj in queryset:
        w.writerow([getattr(obj, f) for f in fields])
    return resp


class BaseAdmin(admin.ModelAdmin):
    actions = [export_csv]


@admin.register(ClothingCategory)
class CategoryAdmin(BaseAdmin):
    list_display = ("__str__", "parent", "display_order")
    list_filter = ("parent",)
    search_fields = ("name",)


@admin.register(Brand)
class BrandAdmin(BaseAdmin):
    list_display = ("name", "city")


class VariantInline(admin.TabularInline):
    model = ProductVariant
    extra = 1


@admin.register(Product)
class ProductAdmin(BaseAdmin):
    list_display = ("thumb", "name", "category", "brand", "price", "colour_family", "stock", "is_active")
    list_filter = ("category", "brand", "colour_family", "is_active")
    search_fields = ("name", "description", "variants__sku")
    list_editable = ("price", "is_active")
    inlines = [VariantInline]

    @admin.display(description="Image")
    def thumb(self, obj):
        return format_html('<img src="{}" style="height:48px;border-radius:6px">', obj.image.url) if obj.image else "—"

    @admin.display(description="Stock")
    def stock(self, obj):
        return obj.total_stock


@admin.register(ProductVariant)
class VariantAdmin(BaseAdmin):
    list_display = ("product", "size", "colour", "stock_quantity", "sku")
    list_filter = ("size", "colour", "product__category")
    search_fields = ("sku", "product__name")
    list_editable = ("stock_quantity",)


@admin.register(SizeChart)
class SizeChartAdmin(BaseAdmin):
    list_display = ("category", "size", "alt_size", "height_min_cm", "height_max_cm", "weight_min_kg", "weight_max_kg")
    list_filter = ("category",)


@admin.register(Customer)
class CustomerAdmin(BaseAdmin):
    list_display = ("name", "phone", "email", "created_at")
    search_fields = ("name", "phone", "email")


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ("variant", "quantity", "unit_price")
    can_delete = False


@admin.register(CustomerOrder)
class OrderAdmin(BaseAdmin):
    list_display = ("reference_code", "customer", "total_amount", "order_status", "tracking_number", "created_at")
    list_filter = ("order_status", "created_at")
    search_fields = ("reference_code", "customer__name", "customer__phone", "tracking_number")
    inlines = [OrderItemInline]
    actions = [export_csv, "mark_packed", "mark_shipped", "mark_delivered", "mark_cancelled"]

    def _set(self, request, qs, status):
        for o in qs:  # save() so tracking number / delivered date are filled in
            o.order_status = status
            o.save()
        self.message_user(request, f"{qs.count()} order(s) marked {status}.")

    @admin.action(description="Mark as Packed")
    def mark_packed(self, request, qs): self._set(request, qs, "packed")

    @admin.action(description="Mark as Shipped (adds tracking number)")
    def mark_shipped(self, request, qs): self._set(request, qs, "shipped")

    @admin.action(description="Mark as Delivered")
    def mark_delivered(self, request, qs): self._set(request, qs, "delivered")

    @admin.action(description="Mark as Cancelled")
    def mark_cancelled(self, request, qs): self._set(request, qs, "cancelled")


@admin.register(ReturnRequest)
class ReturnAdmin(BaseAdmin):
    list_display = ("reference_code", "order", "order_item", "request_type", "status", "created_at")
    list_filter = ("request_type", "status")
    search_fields = ("reference_code", "order__reference_code")
    actions = [export_csv, "approve", "complete", "reject"]

    @admin.action(description="Approve (pickup scheduled)")
    def approve(self, request, qs): qs.update(status="approved")

    @admin.action(description="Mark completed")
    def complete(self, request, qs): qs.update(status="completed")

    @admin.action(description="Reject")
    def reject(self, request, qs): qs.update(status="rejected")


class MessageInline(admin.TabularInline):
    model = ChatMessage
    extra = 0
    can_delete = False
    fields = ("created_at", "sender", "message")
    readonly_fields = ("created_at", "sender", "message")

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Conversation)
class ConversationAdmin(BaseAdmin):
    list_display = ("session_id", "status", "customer", "created_at", "message_count")
    list_filter = ("status",)
    search_fields = ("session_id", "customer__name", "customer__phone")
    readonly_fields = ("session_id", "customer", "state", "created_at")
    inlines = [MessageInline]

    @admin.display(description="Messages")
    def message_count(self, obj):
        return obj.messages.count()


class CartItemInline(admin.TabularInline):
    model = CartItem
    extra = 0


@admin.register(Cart)
class CartAdmin(BaseAdmin):
    list_display = ("id", "session_id", "status", "created_at")
    list_filter = ("status",)
    inlines = [CartItemInline]


@admin.register(BusinessFAQ)
class FAQAdmin(BaseAdmin):
    list_display = ("question", "is_active", "display_order")
    list_editable = ("is_active", "display_order")
    search_fields = ("question", "answer")


@admin.register(HandoffRequest)
class HandoffAdmin(BaseAdmin):
    list_display = ("reference_code", "reason", "status", "conversation", "created_at")
    list_filter = ("status",)
    actions = [export_csv, "resolve"]

    @admin.action(description="Mark resolved")
    def resolve(self, request, qs): qs.update(status="resolved")
