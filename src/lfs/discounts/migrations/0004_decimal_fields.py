"""Turns the float prices, rates and quantities into Decimal fields, after checking that every value fits."""

from django.db import migrations, models

from lfs.core.decimal_migration import check_values_fit


class Migration(migrations.Migration):
    dependencies = [
        ("discounts", "0003_auto_20170210_0722"),
    ]

    operations = [
        migrations.RunPython(
            check_values_fit("discounts", {"discount": {"value": (12, 2)}}), migrations.RunPython.noop
        ),
        migrations.AlterField(
            model_name="discount",
            name="value",
            field=models.DecimalField(decimal_places=2, max_digits=12, verbose_name="Value"),
        ),
    ]
