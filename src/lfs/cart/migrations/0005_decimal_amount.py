"""Turns the quantity of cart items into a Decimal field; 0004 deleted the items it cannot hold."""

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("cart", "0004_delete_items_with_impossible_amounts"),
    ]

    operations = [
        migrations.AlterField(
            model_name="cartitem",
            name="amount",
            field=models.DecimalField(
                blank=True,
                decimal_places=6,
                max_digits=15,
                null=True,
                verbose_name="Quantity",
            ),
        ),
    ]
