"""Replaces the float amounts of orders and order items with the Decimal columns 0008 filled."""

from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("order", "0008_fill_decimal_amount_columns"),
    ]

    operations = [
        migrations.RemoveField(model_name="order", name="price"),
        migrations.RemoveField(model_name="order", name="tax"),
        migrations.RemoveField(model_name="order", name="shipping_price"),
        migrations.RemoveField(model_name="order", name="shipping_tax"),
        migrations.RemoveField(model_name="order", name="payment_price"),
        migrations.RemoveField(model_name="order", name="payment_tax"),
        migrations.RemoveField(model_name="order", name="voucher_price"),
        migrations.RemoveField(model_name="order", name="voucher_tax"),
        migrations.RemoveField(model_name="orderitem", name="price_net"),
        migrations.RemoveField(model_name="orderitem", name="price_gross"),
        migrations.RemoveField(model_name="orderitem", name="tax"),
        migrations.RemoveField(model_name="orderitem", name="product_price_net"),
        migrations.RemoveField(model_name="orderitem", name="product_price_gross"),
        migrations.RemoveField(model_name="orderitem", name="product_tax"),
        migrations.RemoveField(model_name="orderitem", name="product_amount"),
        migrations.RenameField(model_name="order", old_name="price_decimal", new_name="price"),
        migrations.RenameField(model_name="order", old_name="tax_decimal", new_name="tax"),
        migrations.RenameField(model_name="order", old_name="shipping_price_decimal", new_name="shipping_price"),
        migrations.RenameField(model_name="order", old_name="shipping_tax_decimal", new_name="shipping_tax"),
        migrations.RenameField(model_name="order", old_name="payment_price_decimal", new_name="payment_price"),
        migrations.RenameField(model_name="order", old_name="payment_tax_decimal", new_name="payment_tax"),
        migrations.RenameField(model_name="order", old_name="voucher_price_decimal", new_name="voucher_price"),
        migrations.RenameField(model_name="order", old_name="voucher_tax_decimal", new_name="voucher_tax"),
        migrations.RenameField(model_name="orderitem", old_name="price_net_decimal", new_name="price_net"),
        migrations.RenameField(model_name="orderitem", old_name="price_gross_decimal", new_name="price_gross"),
        migrations.RenameField(model_name="orderitem", old_name="tax_decimal", new_name="tax"),
        migrations.RenameField(
            model_name="orderitem", old_name="product_price_net_decimal", new_name="product_price_net"
        ),
        migrations.RenameField(
            model_name="orderitem", old_name="product_price_gross_decimal", new_name="product_price_gross"
        ),
        migrations.RenameField(model_name="orderitem", old_name="product_tax_decimal", new_name="product_tax"),
        migrations.RenameField(model_name="orderitem", old_name="product_amount_decimal", new_name="product_amount"),
    ]
