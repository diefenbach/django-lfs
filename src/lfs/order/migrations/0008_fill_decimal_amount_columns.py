"""Fills the Decimal columns of orders and order items with the amounts LFS showed and charged for the floats.

LFS showed a stored float rounded half up to cents from its exact binary value (the filter ``currency``, and PayPal
charged the same): ``881.2849999999999`` was shown and charged as 881.28. A cast in the database would round the
float's 15-digit text ``881.285`` to 881.29 instead, so the amounts are converted here, not by ``AlterField``.
Historical orders are not calculated again; only what was stored is kept, as Decimal. Quantities keep six decimal
places.
"""

from decimal import ROUND_HALF_UP, Decimal

from django.db import migrations

CENT = Decimal("0.01")
QUANTITY_STEP = Decimal("0.000001")
BATCH_SIZE = 2000

AMOUNTS = {
    "Order": [
        "price",
        "tax",
        "shipping_price",
        "shipping_tax",
        "payment_price",
        "payment_tax",
        "voucher_price",
        "voucher_tax",
    ],
    "OrderItem": ["price_net", "price_gross", "tax", "product_price_net", "product_price_gross", "product_tax"],
}
QUANTITIES = {"Order": [], "OrderItem": ["product_amount"]}


def _shown(value: float | None, step: Decimal) -> Decimal | None:
    """The stored float as LFS showed it: its exact binary value rounded half up to the step."""
    if value is None:
        return None
    return Decimal(value).quantize(step, rounding=ROUND_HALF_UP)


def _copy(apps, schema_editor, convert, source: str, target: str) -> None:
    """Write ``convert(value, step)`` of each ``source`` column (a format with ``{}`` for the field name) into the
    ``target`` column of every order and order item, in batches of single-row updates (``bulk_update`` writes one
    ``CASE`` per column and took minutes for 80,000 rows)."""
    connection = schema_editor.connection
    quote = connection.ops.quote_name
    for model_name in AMOUNTS:
        model = apps.get_model("order", model_name)
        steps = {field: CENT for field in AMOUNTS[model_name]} | {
            field: QUANTITY_STEP for field in QUANTITIES[model_name]
        }
        sources = [model._meta.get_field(source.format(field)).column for field in steps]
        targets = [model._meta.get_field(target.format(field)).column for field in steps]
        table = quote(model._meta.db_table)
        # Table and column names come from the models and are quoted; the values are parameters.
        assignments = ", ".join(f"{quote(column)} = %s" for column in targets)
        update = f"UPDATE {table} SET {assignments} WHERE {quote(model._meta.pk.column)} = %s"  # noqa: S608
        with connection.cursor() as cursor:
            cursor.execute(f"SELECT {quote(model._meta.pk.column)}, {', '.join(map(quote, sources))} FROM {table}")  # noqa: S608
            rows = cursor.fetchall()
        with connection.cursor() as cursor:
            for start in range(0, len(rows), BATCH_SIZE):
                cursor.executemany(
                    update,
                    [
                        [convert(value, step) for value, step in zip(row[1:], steps.values())] + [row[0]]
                        for row in rows[start : start + BATCH_SIZE]
                    ],
                )


def fill_decimal_columns(apps, schema_editor):
    _copy(apps, schema_editor, _shown, "{}", "{}_decimal")


def fill_float_columns(apps, schema_editor):
    """Reverse: copy the Decimal amounts back into the float columns."""
    _copy(apps, schema_editor, lambda value, step: None if value is None else float(value), "{}_decimal", "{}")


class Migration(migrations.Migration):
    dependencies = [
        ("order", "0007_add_decimal_amount_columns"),
    ]

    operations = [
        migrations.RunPython(fill_decimal_columns, fill_float_columns),
    ]
