from decimal import Decimal

from django.db import models
from django.utils import timezone

from core.models import CustomerBase, TimeStamped
from core.utils import random_digits

from .constants import COLOUR_HEX


class ClothingCategory(models.Model):
    name = models.CharField(max_length=80)
    parent = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.CASCADE, related_name="children"
    )
    description = models.CharField(max_length=255, blank=True)
    display_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["display_order", "name"]
        verbose_name_plural = "clothing categories"
        unique_together = [("parent", "name")]

    def __str__(self):
        return f"{self.parent.name} › {self.name}" if self.parent else self.name

    @property
    def top_level(self):
        return self.parent or self


class Brand(models.Model):
    name = models.CharField(max_length=80, unique=True)
    city = models.CharField(max_length=80, default="Chennai")
    description = models.CharField(max_length=255, blank=True)

    def __str__(self):
        return self.name


class Product(TimeStamped):
    category = models.ForeignKey(ClothingCategory, on_delete=models.PROTECT, related_name="products")
    brand = models.ForeignKey(Brand, on_delete=models.PROTECT, related_name="products")
    name = models.CharField(max_length=140)
    description = models.TextField(blank=True)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    cost_price = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0"),
                                     help_text="What one piece costs you (used for profit reports)")
    image = models.ImageField(upload_to="products/", blank=True)
    colour_family = models.CharField(max_length=40, help_text="Main colour, e.g. Black, Indigo")
    badge = models.CharField(max_length=60, blank=True, help_text="Optional tag, e.g. Bestseller")
    is_active = models.BooleanField(default=True)
    discount_percent = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return self.name

    @property
    def sale_price(self):
        return (self.price * (100 - self.discount_percent) / 100).quantize(Decimal("1"))

    @property
    def colour_hex(self):
        return COLOUR_HEX.get(self.colour_family.lower(), "#888888")

    @property
    def total_stock(self):
        return sum(v.stock_quantity for v in self.variants.all())


class ProductVariant(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="variants")
    size = models.CharField(max_length=10)
    colour = models.CharField(max_length=40)
    stock_quantity = models.PositiveIntegerField(default=0)
    sku = models.CharField(max_length=40, unique=True)

    class Meta:
        ordering = ["id"]
        unique_together = [("product", "size", "colour")]

    def __str__(self):
        return f"{self.product.name} · {self.size} · {self.colour}"


class SizeChart(models.Model):
    category = models.ForeignKey(
        ClothingCategory, on_delete=models.CASCADE, related_name="size_chart",
        limit_choices_to={"parent__isnull": True},
    )
    size = models.CharField(max_length=10)
    alt_size = models.CharField(max_length=10, blank=True, help_text="e.g. waist 30 for men's S")
    chest_min_cm = models.PositiveSmallIntegerField()
    chest_max_cm = models.PositiveSmallIntegerField()
    waist_min_cm = models.PositiveSmallIntegerField()
    waist_max_cm = models.PositiveSmallIntegerField()
    hip_min_cm = models.PositiveSmallIntegerField()
    hip_max_cm = models.PositiveSmallIntegerField()
    height_min_cm = models.PositiveSmallIntegerField()
    height_max_cm = models.PositiveSmallIntegerField()
    weight_min_kg = models.PositiveSmallIntegerField()
    weight_max_kg = models.PositiveSmallIntegerField()
    display_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["category", "display_order"]
        unique_together = [("category", "size")]

    def __str__(self):
        return f"{self.category.name} {self.size}"


class Customer(CustomerBase):
    city = models.CharField(max_length=80, blank=True)
    age = models.PositiveSmallIntegerField(null=True, blank=True)


class Campaign(TimeStamped):
    """A discount offer / coupon code (percentage off the bag total)."""
    code = models.CharField(max_length=20, unique=True)
    name = models.CharField(max_length=80)
    discount_percent = models.PositiveSmallIntegerField(default=10)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.code} ({self.discount_percent}%)"


class Conversation(TimeStamped):
    class Status(models.TextChoices):
        BOT = "bot", "Bot"
        HANDOFF = "handoff", "Handed to staff"
        CLOSED = "closed", "Closed"

    customer = models.ForeignKey(Customer, null=True, blank=True, on_delete=models.SET_NULL)
    session_id = models.UUIDField(db_index=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.BOT)
    state = models.JSONField(default=dict, blank=True)  # multi-step flow memory

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Chat {str(self.session_id)[:8]}"


class ChatMessage(TimeStamped):
    class Sender(models.TextChoices):
        USER = "user", "User"
        BOT = "bot", "Bot"
        STAFF = "staff", "Staff"

    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name="messages")
    sender = models.CharField(max_length=6, choices=Sender.choices)
    message = models.TextField()
    metadata = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return f"{self.sender}: {self.message[:40]}"


class Cart(TimeStamped):
    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        ORDERED = "ordered", "Ordered"
        ABANDONED = "abandoned", "Abandoned"

    customer = models.ForeignKey(Customer, null=True, blank=True, on_delete=models.SET_NULL)
    session_id = models.UUIDField(db_index=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.ACTIVE)

    def __str__(self):
        return f"Cart {self.pk} ({self.status})"


class CartItem(models.Model):
    cart = models.ForeignKey(Cart, on_delete=models.CASCADE, related_name="items")
    variant = models.ForeignKey(ProductVariant, on_delete=models.CASCADE)
    quantity = models.PositiveSmallIntegerField(default=1)
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)

    class Meta:
        ordering = ["id"]
        unique_together = [("cart", "variant")]

    @property
    def line_total(self):
        return self.unit_price * self.quantity


class CustomerOrder(TimeStamped):
    class Status(models.TextChoices):
        PLACED = "placed", "Placed"
        PACKED = "packed", "Packed"
        SHIPPED = "shipped", "Shipped"
        DELIVERED = "delivered", "Delivered"
        CANCELLED = "cancelled", "Cancelled"

    customer = models.ForeignKey(Customer, on_delete=models.PROTECT, related_name="orders")
    reference_code = models.CharField(max_length=12, unique=True, db_index=True)
    total_amount = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0"))
    order_status = models.CharField(max_length=10, choices=Status.choices, default=Status.PLACED)
    tracking_number = models.CharField(max_length=30, blank=True)
    payment_method = models.CharField(max_length=10, default="cod", choices=[("cod", "Cash on delivery"), ("upi", "UPI"), ("card", "Card")])
    campaign = models.ForeignKey(Campaign, null=True, blank=True, on_delete=models.SET_NULL, related_name="orders")
    discount_amount = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0"))
    delivery_address = models.TextField()
    delivered_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.reference_code

    def save(self, *args, **kwargs):
        # Keep tracking number / delivered date in step with status changes made in admin.
        if self.order_status in ("shipped", "delivered") and not self.tracking_number:
            self.tracking_number = f"CHN-{random_digits(7)}"
        if self.order_status == "delivered" and not self.delivered_at:
            self.delivered_at = timezone.now()
        super().save(*args, **kwargs)


class OrderItem(models.Model):
    order = models.ForeignKey(CustomerOrder, on_delete=models.CASCADE, related_name="items")
    variant = models.ForeignKey(ProductVariant, on_delete=models.PROTECT)
    quantity = models.PositiveSmallIntegerField(default=1)
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)  # price at purchase time
    unit_cost = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0"))  # cost at purchase time

    @property
    def line_total(self):
        return self.unit_price * self.quantity

    def __str__(self):
        return f"{self.quantity} × {self.variant}"


class ReturnRequest(TimeStamped):
    class Type(models.TextChoices):
        RETURN = "return", "Return"
        EXCHANGE = "exchange", "Exchange"

    class Status(models.TextChoices):
        REQUESTED = "requested", "Requested"
        APPROVED = "approved", "Approved – pickup scheduled"
        COMPLETED = "completed", "Completed"
        REJECTED = "rejected", "Rejected"

    order = models.ForeignKey(CustomerOrder, on_delete=models.CASCADE, related_name="returns")
    order_item = models.ForeignKey(OrderItem, on_delete=models.CASCADE, related_name="returns")
    reference_code = models.CharField(max_length=12, unique=True)
    request_type = models.CharField(max_length=10, choices=Type.choices)
    reason = models.CharField(max_length=300)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.REQUESTED)

    def __str__(self):
        return self.reference_code


class ProductReview(TimeStamped):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="reviews")
    customer = models.ForeignKey(Customer, null=True, blank=True, on_delete=models.SET_NULL)
    rating = models.PositiveSmallIntegerField(default=5)  # 1-5
    comment = models.CharField(max_length=400, blank=True)

    class Meta:
        ordering = ["-id"]

    def __str__(self):
        return f"{self.product.name}: {self.rating}★"


class BusinessFAQ(models.Model):
    question = models.CharField(max_length=200)
    answer = models.TextField()
    is_active = models.BooleanField(default=True)
    display_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["display_order", "id"]
        verbose_name = "FAQ"

    def __str__(self):
        return self.question


class HandoffRequest(TimeStamped):
    class Status(models.TextChoices):
        OPEN = "open", "Open"
        RESOLVED = "resolved", "Resolved"

    conversation = models.ForeignKey(
        Conversation, null=True, blank=True, on_delete=models.SET_NULL, related_name="handoffs"
    )
    reason = models.CharField(max_length=300)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.OPEN)

    class Meta:
        ordering = ["-created_at"]

    @property
    def reference_code(self):
        return f"HR-{200 + self.pk}"

    def __str__(self):
        return self.reference_code
