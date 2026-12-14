"""The check LFS 2.0's migrations run before they turn float prices, rates and quantities into Decimal fields.

The database casts each float to the Decimal column. That is exact for every value the column can hold once the
noise of the float is gone (``0.30000000000000004`` becomes 0.30), but it would round a price like 9.999 or a
quantity with seven decimal places, and stop with an error at a value too large for the column. The check finds
such values first and stops the migration with the rows to correct, so no amount changes without notice.
"""

from collections.abc import Callable
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from django.apps.registry import Apps
from django.db.backends.base.schema import BaseDatabaseSchemaEditor

_FLOAT_NOISE_STEP = Decimal("1e-9")
_SHOWN_IDS = 10

FieldSpecs = dict[str, dict[str, tuple[int, int]]]
"""Model name to field name to the ``(max_digits, decimal_places)`` of the new Decimal field."""


def fits(value: float | None, max_digits: int, decimal_places: int) -> bool:
    """Return whether the float, without its noise, fits a Decimal field of that size without rounding."""
    if value is None:
        return True
    try:
        decimal = Decimal(repr(value)).quantize(_FLOAT_NOISE_STEP, rounding=ROUND_HALF_UP)
    except InvalidOperation:  # nan, inf, or too many digits for the context
        return False
    step = Decimal(1).scaleb(-decimal_places)
    return decimal == decimal.quantize(step) and abs(decimal) < Decimal(10) ** (max_digits - decimal_places)


def check_values_fit(app_label: str, fields: FieldSpecs) -> Callable[[Apps, BaseDatabaseSchemaEditor], None]:
    """Return a ``RunPython`` function that raises ``ValueError`` when a stored value does not fit its new field.

    The message names each such field with the number of values and the first ids, e.g.
    ``catalog.Product.price: 1 value has more decimal places than 2 or more than 10 digits before the point (ids 7)``.
    """

    def check(apps: Apps, schema_editor: BaseDatabaseSchemaEditor) -> None:
        problems = []
        for model_name, specs in fields.items():
            model = apps.get_model(app_label, model_name)
            for field, (max_digits, decimal_places) in specs.items():
                ids = [
                    pk
                    for pk, value in model.objects.order_by("pk").values_list("pk", field).iterator()
                    if not fits(value, max_digits, decimal_places)
                ]
                if ids:
                    shown = ", ".join(str(pk) for pk in ids[:_SHOWN_IDS]) + (", ..." if len(ids) > _SHOWN_IDS else "")
                    problems.append(
                        f"{app_label}.{model._meta.object_name}.{field}: {len(ids)} value{'s' if len(ids) > 1 else ''} "
                        f"{'have' if len(ids) > 1 else 'has'} more decimal places than {decimal_places} or more than "
                        f"{max_digits - decimal_places} digits before the point (ids {shown})"
                    )
        if problems:
            raise ValueError(
                "These values would change when they become Decimal; correct them and run migrate again "
                "(see the upgrade notes of LFS 2.0):\n" + "\n".join(problems)
            )

    return check
