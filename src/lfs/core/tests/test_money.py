"""lfs.core.money: rounding amounts to cents (half up) and quantities to three decimal places, also for floats that
carry noise just below a half cent."""

from decimal import Decimal

import pytest

from lfs.core.money import round_money, to_quantity


@pytest.mark.parametrize(
    "value, cents",
    [
        # Float noise just below the half cent is not a real value below it.
        (0.05 * 10 * 1.19, "0.60"),
        (881.2849999999999, "881.29"),
        (1.15 * 10 / 100, "0.12"),
        (15.325 * 3, "45.98"),
        (0.1 + 0.2, "0.30"),
        # Half a cent rounds up, also below zero (away from zero).
        (Decimal("0.005"), "0.01"),
        (Decimal("-0.005"), "-0.01"),
        (-0.005, "-0.01"),
        # A float clearly below the half cent stays below.
        (1.004999, "1.00"),
        (2, "2.00"),
        (0, "0.00"),
    ],
)
def test_round_money_rounds_half_up_to_cents(value, cents):
    assert round_money(value) == Decimal(cents)
    assert round_money(value).as_tuple().exponent == -2


def test_round_money_takes_a_decimal_as_it_is():
    """Only floats are cleaned of noise; a Decimal just below the half cent is really below it."""
    assert round_money(Decimal("1.004999999999")) == Decimal("1.00")


@pytest.mark.parametrize(
    "value, quantity",
    [(3 * 1.3, "3.900"), (2.5, "2.500"), (1.3333, "1.333"), (0.0005, "0.001"), (Decimal("4"), "4.000"), (3, "3.000")],
)
def test_to_quantity_rounds_half_up_to_three_decimal_places(value, quantity):
    assert to_quantity(value) == Decimal(quantity)


@pytest.mark.parametrize("value", [None, "abc", float("nan"), float("inf")])
def test_round_money_refuses_what_is_no_amount(value):
    with pytest.raises((TypeError, ValueError, ArithmeticError)):
        round_money(value)
