"""Adds a Decimal column next to each float amount of orders and order items; 0008 fills them, 0009 replaces the
float columns with them."""

from decimal import Decimal

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("order", "0006_settings_independent_fields"),
    ]

    operations = [
        migrations.AddField(
            model_name="order",
            name="price_decimal",
            field=models.DecimalField(decimal_places=2, default=Decimal("0.00"), max_digits=12, verbose_name="Price"),
        ),
        migrations.AddField(
            model_name="order",
            name="tax_decimal",
            field=models.DecimalField(decimal_places=2, default=Decimal("0.00"), max_digits=12, verbose_name="Tax"),
        ),
        migrations.AddField(
            model_name="order",
            name="shipping_price_decimal",
            field=models.DecimalField(
                decimal_places=2, default=Decimal("0.00"), max_digits=12, verbose_name="Shipping Price"
            ),
        ),
        migrations.AddField(
            model_name="order",
            name="shipping_tax_decimal",
            field=models.DecimalField(
                decimal_places=2, default=Decimal("0.00"), max_digits=12, verbose_name="Shipping Tax"
            ),
        ),
        migrations.AddField(
            model_name="order",
            name="payment_price_decimal",
            field=models.DecimalField(
                decimal_places=2, default=Decimal("0.00"), max_digits=12, verbose_name="Payment Price"
            ),
        ),
        migrations.AddField(
            model_name="order",
            name="payment_tax_decimal",
            field=models.DecimalField(
                decimal_places=2, default=Decimal("0.00"), max_digits=12, verbose_name="Payment Tax"
            ),
        ),
        migrations.AddField(
            model_name="order",
            name="voucher_price_decimal",
            field=models.DecimalField(
                decimal_places=2, default=Decimal("0.00"), max_digits=12, verbose_name="Voucher value"
            ),
        ),
        migrations.AddField(
            model_name="order",
            name="voucher_tax_decimal",
            field=models.DecimalField(
                decimal_places=2, default=Decimal("0.00"), max_digits=12, verbose_name="Voucher tax"
            ),
        ),
        migrations.AddField(
            model_name="orderitem",
            name="price_net_decimal",
            field=models.DecimalField(
                decimal_places=2, default=Decimal("0.00"), max_digits=12, verbose_name="Price net"
            ),
        ),
        migrations.AddField(
            model_name="orderitem",
            name="price_gross_decimal",
            field=models.DecimalField(
                decimal_places=2, default=Decimal("0.00"), max_digits=12, verbose_name="Price gross"
            ),
        ),
        migrations.AddField(
            model_name="orderitem",
            name="tax_decimal",
            field=models.DecimalField(decimal_places=2, default=Decimal("0.00"), max_digits=12, verbose_name="Tax"),
        ),
        migrations.AddField(
            model_name="orderitem",
            name="product_price_net_decimal",
            field=models.DecimalField(
                decimal_places=2, default=Decimal("0.00"), max_digits=12, verbose_name="Product price net"
            ),
        ),
        migrations.AddField(
            model_name="orderitem",
            name="product_price_gross_decimal",
            field=models.DecimalField(
                decimal_places=2, default=Decimal("0.00"), max_digits=12, verbose_name="Product price gross"
            ),
        ),
        migrations.AddField(
            model_name="orderitem",
            name="product_tax_decimal",
            field=models.DecimalField(
                decimal_places=2, default=Decimal("0.00"), max_digits=12, verbose_name="Product tax"
            ),
        ),
        migrations.AddField(
            model_name="orderitem",
            name="product_amount_decimal",
            field=models.DecimalField(
                blank=True, decimal_places=6, max_digits=15, null=True, verbose_name="Product quantity"
            ),
        ),
    ]
