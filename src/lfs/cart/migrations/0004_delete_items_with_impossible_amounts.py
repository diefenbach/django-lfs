"""Deletes cart items whose quantity the Decimal field of 0005 cannot hold (more than 999,999,999 or more than six
decimal places, as left by bots: shops had amounts up to 1e62). Carts are no orders: nothing else changes."""

from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from django.db import migrations

QUANTITY_STEP = Decimal("0.000001")
LIMIT = Decimal("1e9")


def _fits(amount: float | None) -> bool:
    if amount is None:
        return True
    try:
        decimal = Decimal(repr(amount)).quantize(Decimal("1e-9"), rounding=ROUND_HALF_UP)
    except InvalidOperation:
        return False
    return abs(decimal) < LIMIT and decimal == decimal.quantize(QUANTITY_STEP)


def delete_items_with_impossible_amounts(apps, schema_editor):
    CartItem = apps.get_model("cart", "CartItem")
    ids = [pk for pk, amount in CartItem.objects.values_list("pk", "amount").iterator() if not _fits(amount)]
    CartItem.objects.filter(pk__in=ids).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("cart", "0003_alter_cart_user"),
    ]

    operations = [
        migrations.RunPython(delete_items_with_impossible_amounts, migrations.RunPython.noop),
    ]
