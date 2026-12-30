from django.contrib import admin
from . import models
for x in (models.Cost, models.Order, models.Item, models.Return, models.Review):
    admin.site.register(x)
