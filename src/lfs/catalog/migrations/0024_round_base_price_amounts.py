"""Rounds base price amounts with more than six decimal places half up to six, the precision 0025 gives them.

A base price amount is a factor (``1 / 2.136`` packages per m2 is stored as ``0.4681647``), not a quantity a
customer buys; six decimal places change a base price by less than a millionth. Every other value has to fit its
Decimal field exactly, which 0025 checks.
"""

from decimal import ROUND_HALF_UP, Decimal

from django.db import migrations

STEP = Decimal("0.000001")


def round_base_price_amounts(apps, schema_editor):
    Product = apps.get_model("catalog", "Product")
    rounded = []
    for product in Product.objects.exclude(base_price_amount=None).only("pk", "base_price_amount").iterator():
        noise_free = Decimal(repr(product.base_price_amount)).quantize(Decimal("1e-9"), rounding=ROUND_HALF_UP)
        if noise_free != noise_free.quantize(STEP):
            product.base_price_amount = float(noise_free.quantize(STEP, rounding=ROUND_HALF_UP))
            rounded.append(product)
    Product.objects.bulk_update(rounded, ["base_price_amount"], batch_size=100)


class Migration(migrations.Migration):
    dependencies = [
        ("catalog", "0023_move_variant_reviews_to_parent"),
    ]

    operations = [
        migrations.RunPython(round_base_price_amounts, migrations.RunPython.noop),
    ]
