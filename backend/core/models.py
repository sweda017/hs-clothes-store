"""Shared abstract models used by every chatbot project."""
from django.db import models


class TimeStamped(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        abstract = True


class CustomerBase(TimeStamped):
    name = models.CharField(max_length=120, blank=True)
    phone = models.CharField(max_length=20, blank=True, db_index=True)
    email = models.EmailField(blank=True)

    class Meta:
        abstract = True

    def __str__(self):
        return self.name or self.phone or f"Customer #{self.pk}"
