from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("clothing", "0002_admin_analytics")]
    operations = [migrations.AddField("product", "discount_percent", models.PositiveSmallIntegerField(default=0))]
