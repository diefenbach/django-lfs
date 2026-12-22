"""Turns the float prices, rates and quantities into Decimal fields, after checking that every value fits."""

from decimal import Decimal
from django.db import migrations, models

from lfs.core.decimal_migration import check_values_fit


class Migration(migrations.Migration):
    dependencies = [
        ("customer_tax", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(
            check_values_fit("customer_tax", {"customertax": {"rate": (5, 2)}}), migrations.RunPython.noop
        ),
        migrations.AlterField(
            model_name="customertax",
            name="rate",
            field=models.DecimalField(
                decimal_places=2,
                default=Decimal("0"),
                max_digits=5,
                verbose_name="Rate",
            ),
        ),
    ]
