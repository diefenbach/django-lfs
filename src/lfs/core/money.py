"""Rounding of money and quantities: the one place where LFS rounds an amount to cents.

LFS rounds every amount the customer sees as a value of its own (unit price, cart line, shipping, payment, discount,
voucher) to whole cents, half up, and adds the rounded parts to get totals; see "Money and rounding" in the developer
documentation. Both functions accept floats too and first drop the noise a float carries below a half cent
(``0.05 * 10 * 1.19`` is ``0.5949999999999999``, not ``0.595``).

Since LFS 2.0 every amount LFS calculates and stores is a ``Decimal``. Floats still come from price calculators
written for LFS 1.x (see ``calculated_money``) and from model fields a float was assigned to before the object was
read again from the database (Django converts a value only when it reads it), so LFS rounds field values with these
functions instead of trusting their type.
"""

import warnings
from collections.abc import Iterable
from decimal import ROUND_HALF_UP, Decimal
from typing import NamedTuple

CENT = Decimal("0.01")
"""The smallest amount of money LFS stores and shows."""

QUANTITY_STEP = Decimal("0.000001")
"""The smallest quantity of a product in a cart or an order."""

_FLOAT_NOISE_STEP = Decimal("1e-9")


def to_decimal(value: Decimal | float | int) -> Decimal:
    """Return the value as a finite Decimal, unrounded; a float without its noise below a billionth.

    For tax rates and other numbers that are multiplied with money. Raises ``ValueError``, ``TypeError`` or
    ``decimal.InvalidOperation`` for a value that is no finite number.
    """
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
    return to_decimal(value).quantize(CENT, rounding=ROUND_HALF_UP)


def to_quantity(value: Decimal | float | int) -> Decimal:
    """Return the quantity rounded half up to six decimal places, the precision of quantities in LFS.

    A packing unit makes quantities like ``3 * 1.3`` (``3.9000000000000004``); this gives ``Decimal("3.900000")``.
    """
    return to_decimal(value).quantize(QUANTITY_STEP, rounding=ROUND_HALF_UP)


def calculated_money(value: Decimal | float | int, calculator: object, method: str) -> Decimal:
    """Return the amount a price calculator's ``method`` returned as a Decimal.

    A Decimal is returned as it is. A float or int, as calculators written for LFS 1.x return, is rounded to cents
    and a ``DeprecationWarning`` names the calculator; LFS calls this wherever it calls a calculator, so such a
    calculator keeps working for one release instead of failing with a ``TypeError`` in the checkout.
    """
    if isinstance(value, Decimal):
        return value
    calculator_class = type(calculator)
    warnings.warn(
        f"{calculator_class.__module__}.{calculator_class.__qualname__}.{method} returned {type(value).__name__}; "
        "price calculators return Decimal since LFS 2.0, other types will fail in LFS 2.1.",
        DeprecationWarning,
        stacklevel=3,
    )
    return round_money(value)


def sum_money(amounts: Iterable[Decimal | float | int]) -> Decimal:
    """Return the sum of the amounts, each rounded to cents: a total is the sum of the rounded parts."""
    return sum((round_money(amount) for amount in amounts), Decimal("0.00"))


class MoneyAmounts(NamedTuple):
    """The rounded gross, net and tax of a price; gross is always net plus tax."""

    gross: Decimal
    net: Decimal
    tax: Decimal

    @classmethod
    def from_gross(cls, gross: Decimal | float, rate: Decimal) -> "MoneyAmounts":
        """Round a price that includes tax at ``rate`` percent; the tax is the rounded share of the rounded gross."""
        gross = round_money(gross)
        tax = round_money(gross * rate / (100 + rate))
        return cls(gross, gross - tax, tax)

    @classmethod
    def from_net(cls, net: Decimal | float, rate: Decimal) -> "MoneyAmounts":
        """Round a price that excludes tax at ``rate`` percent; the tax is the rounded share of the rounded net."""
        net = round_money(net)
        tax = round_money(net * rate / 100)
        return cls(net + tax, net, tax)

    @classmethod
    def from_gross_and_tax(cls, gross: Decimal | float, tax: Decimal | float) -> "MoneyAmounts":
        """Round a gross price and its tax each; the net is the difference. For amounts whose tax is no share of
        one rate, such as a percentage voucher on a cart with 7 and 19 % (or shipping from a price calculator)."""
        gross = round_money(gross)
        tax = round_money(tax)
        return cls(gross, gross - tax, tax)
