"""Turns the float prices, rates and quantities into Decimal fields, after checking that every value fits."""

from decimal import Decimal
from django.db import migrations, models

from lfs.core.decimal_migration import check_values_fit


class Migration(migrations.Migration):
    dependencies = [
        ("shipping", "0005_settings_independent_fields"),
    ]

    operations = [
        migrations.RunPython(
            check_values_fit(
                "shipping", {"shippingmethod": {"price": (12, 2)}, "shippingmethodprice": {"price": (12, 2)}}
            ),
            migrations.RunPython.noop,
        ),
        migrations.AlterField(
            model_name="shippingmethod",
            name="price",
            field=models.DecimalField(
                decimal_places=2,
                default=Decimal("0.00"),
                max_digits=12,
                verbose_name="Price",
            ),
        ),
        migrations.AlterField(
            model_name="shippingmethodprice",
            name="price",
            field=models.DecimalField(
                decimal_places=2,
                default=Decimal("0.00"),
                max_digits=12,
                verbose_name="Price",
            ),
        ),
    ]
