"""Turns the float prices, rates and quantities into Decimal fields, after checking that every value fits."""

from decimal import Decimal
from django.db import migrations, models

from lfs.core.decimal_migration import check_values_fit


class Migration(migrations.Migration):
    dependencies = [
        ("catalog", "0024_round_base_price_amounts"),
    ]

    operations = [
        migrations.RunPython(
            check_values_fit(
                "catalog",
                {
                    "product": {
                        "base_price_amount": (15, 6),
                        "effective_price": (12, 2),
                        "for_sale_price": (12, 2),
                        "packing_unit": (15, 6),
                        "price": (12, 2),
                        "stock_amount": (15, 6),
                    },
                    "productaccessories": {"quantity": (15, 6)},
                    "property": {"price": (12, 2)},
                    "propertyoption": {"price": (12, 2)},
                },
            ),
            migrations.RunPython.noop,
        ),
        migrations.AlterField(
            model_name="product",
            name="base_price_amount",
            field=models.DecimalField(
                blank=True,
                decimal_places=6,
                default=Decimal("0"),
                max_digits=15,
                null=True,
                verbose_name="Base price amount",
            ),
        ),
        migrations.AlterField(
            model_name="product",
            name="effective_price",
            field=models.DecimalField(blank=True, decimal_places=2, max_digits=12, verbose_name="Price"),
        ),
        migrations.AlterField(
            model_name="product",
            name="for_sale_price",
            field=models.DecimalField(
                decimal_places=2,
                default=Decimal("0.00"),
                max_digits=12,
                verbose_name="For sale price",
            ),
        ),
        migrations.AlterField(
            model_name="product",
            name="packing_unit",
            field=models.DecimalField(
                blank=True,
                decimal_places=6,
                max_digits=15,
                null=True,
                verbose_name="Amount per packing",
            ),
        ),
        migrations.AlterField(
            model_name="product",
            name="price",
            field=models.DecimalField(
                decimal_places=2,
                default=Decimal("0.00"),
                max_digits=12,
                verbose_name="Price",
            ),
        ),
        migrations.AlterField(
            model_name="product",
            name="stock_amount",
            field=models.DecimalField(
                decimal_places=6,
                default=Decimal("0"),
                max_digits=15,
                verbose_name="Stock amount",
            ),
        ),
        migrations.AlterField(
            model_name="productaccessories",
            name="quantity",
            field=models.DecimalField(
                decimal_places=6,
                default=Decimal("1"),
                max_digits=15,
                verbose_name="Quantity",
            ),
        ),
        migrations.AlterField(
            model_name="property",
            name="price",
            field=models.DecimalField(
                blank=True,
                decimal_places=2,
                max_digits=12,
                null=True,
                verbose_name="Price",
            ),
        ),
        migrations.AlterField(
            model_name="propertyoption",
            name="price",
            field=models.DecimalField(
                blank=True,
                decimal_places=2,
                default=Decimal("0.00"),
                max_digits=12,
                null=True,
                verbose_name="Price",
            ),
        ),
    ]
