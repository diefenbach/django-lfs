"""Turns the float prices, rates and quantities into Decimal fields, after checking that every value fits."""

from decimal import Decimal
from django.db import migrations, models

from lfs.core.decimal_migration import check_values_fit


class Migration(migrations.Migration):
    dependencies = [
        ("voucher", "0005_voucherreservation"),
    ]

    operations = [
        migrations.RunPython(
            check_values_fit("voucher", {"voucher": {"effective_from": (12, 2), "value": (12, 2)}}),
            migrations.RunPython.noop,
        ),
        migrations.AlterField(
            model_name="voucher",
            name="effective_from",
            field=models.DecimalField(decimal_places=2, default=Decimal("0.00"), max_digits=12),
        ),
        migrations.AlterField(
            model_name="voucher",
            name="value",
            field=models.DecimalField(decimal_places=2, default=Decimal("0.00"), max_digits=12),
        ),
    ]
