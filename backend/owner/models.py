from django.db import models as m
from django.utils import timezone

class Cost(m.Model):
    product = m.OneToOneField("clothing.Product", m.CASCADE, related_name="cost")
    price = m.DecimalField(max_digits=10, decimal_places=2)

class Order(m.Model):
    customer = m.ForeignKey("clothing.Customer", m.SET_NULL, null=True)
    created = m.DateTimeField(default=timezone.now)
    status = m.CharField(max_length=12, default="pending")  # pending processing delivered cancelled
    payment = m.CharField(max_length=20, default="UPI")
    city = m.CharField(max_length=60, blank=True)
    age = m.PositiveSmallIntegerField(null=True)
    coupon = m.CharField(max_length=30, blank=True)
    campaign = m.CharField(max_length=60, blank=True)
    discount = m.FloatField(default=0)

class Item(m.Model):
    order = m.ForeignKey(Order, m.CASCADE, related_name="items")
    variant = m.ForeignKey("clothing.ProductVariant", m.PROTECT)
    qty = m.PositiveIntegerField()
    price = m.FloatField()
    cost = m.FloatField()

class Return(m.Model):
    item = m.ForeignKey(Item, m.CASCADE)
    created = m.DateTimeField(default=timezone.now)
    reason = m.CharField(max_length=80)
    refund = m.FloatField(default=0)
    refunded = m.BooleanField(default=False)
    exchange = m.BooleanField(default=False)

class Review(m.Model):
    product = m.ForeignKey("clothing.Product", m.CASCADE)
    rating = m.PositiveSmallIntegerField()
    comment = m.TextField(blank=True)
