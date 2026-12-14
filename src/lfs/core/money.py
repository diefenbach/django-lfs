"""Rounding of money and quantities: the one place where LFS rounds an amount to cents.

LFS rounds every amount the customer sees as a value of its own (unit price, cart line, shipping, payment, discount,
voucher) to whole cents, half up, and adds the rounded parts to get totals; see "Money and rounding" in the developer
documentation. Prices and quantities are still floats in the database, so both functions accept floats and first
drop the noise a float carries below a half cent (``0.05 * 10 * 1.19`` is ``0.5949999999999999``, not ``0.595``).
"""

from decimal import ROUND_HALF_UP, Decimal

CENT = Decimal("0.01")
"""The smallest amount of money LFS stores and shows."""

QUANTITY_STEP = Decimal("0.001")
"""The smallest quantity of a product in a cart or an order."""

_FLOAT_NOISE_STEP = Decimal("1e-9")


def _to_decimal(value: Decimal | float | int) -> Decimal:
    """Return the value as a finite Decimal; a float without the noise below a billionth."""
    decimal = Decimal(repr(value)) if isinstance(value, float) else Decimal(value)
    if not decimal.is_finite():
        raise ValueError(f"{value!r} is no amount")
    if isinstance(value, float):
        decimal = decimal.quantize(_FLOAT_NOISE_STEP, rounding=ROUND_HALF_UP)
    return decimal


def round_money(value: Decimal | float | int) -> Decimal:
    """Return the amount rounded half up (away from zero) to whole cents.

    Raises ``ValueError``, ``TypeError`` or ``decimal.InvalidOperation`` for a value that is no finite number.
    """
    return _to_decimal(value).quantize(CENT, rounding=ROUND_HALF_UP)


def to_quantity(value: Decimal | float | int) -> Decimal:
    """Return the quantity rounded half up to three decimal places, the precision of quantities in LFS.

    A packing unit makes quantities like ``3 * 1.3`` (``3.9000000000000004``); this gives ``Decimal("3.900")``.
    """
    return _to_decimal(value).quantize(QUANTITY_STEP, rounding=ROUND_HALF_UP)
