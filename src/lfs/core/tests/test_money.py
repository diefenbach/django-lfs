"""lfs.core.money: rounding amounts to cents (half up) and quantities to six decimal places, also for floats that
carry noise just below a half cent."""

from decimal import Decimal

import pytest

from lfs.core.money import MoneyAmounts, round_money, sum_money, to_quantity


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
    [
        (3 * 1.3, "3.9"),
        (3 * 0.715208, "2.145624"),  # three packages of tiles of 0.715208 m2 each
        (0.39215, "0.39215"),
        (1.0000005, "1.000001"),
        (Decimal("4"), "4"),
        (3, "3"),
    ],
)
def test_to_quantity_rounds_half_up_to_six_decimal_places(value, quantity):
    assert to_quantity(value) == Decimal(quantity)


@pytest.mark.parametrize("value", [None, "abc", float("nan"), float("inf")])
def test_round_money_refuses_what_is_no_amount(value):
    with pytest.raises((TypeError, ValueError, ArithmeticError)):
        round_money(value)


def test_sum_money_adds_the_rounded_amounts_without_float_noise():
    """0.1 + 0.2 - 0.3 is 5.55e-17 with floats, and 0.005 + 0.005 rounds to 0.01 only when added first."""
    assert sum_money([0.1, 0.2, -0.3]) == Decimal("0.00")
    assert sum_money([Decimal("0.005"), Decimal("0.005")]) == Decimal("0.02")
    assert sum_money([]) == Decimal("0.00")


@pytest.mark.parametrize(
    "net, rate, gross, tax",
    [
        (0.5, "19", "0.60", "0.10"),  # 0.595
        (30.12, "7", "32.23", "2.11"),  # 32.2284
        (Decimal("13.31667"), "19", "15.85", "2.53"),  # the net is rounded first: 13.32
        (1, "0", "1.00", "0.00"),
    ],
)
def test_amounts_from_a_net_price(net, rate, gross, tax):
    amounts = MoneyAmounts.from_net(net, Decimal(rate))

    assert (amounts.gross, amounts.tax) == (Decimal(gross), Decimal(tax))
    assert amounts.gross == amounts.net + amounts.tax


@pytest.mark.parametrize(
    "gross, rate, tax",
    [(45.99, "19", "7.34"), (38.325, "19", "6.12"), (1.07, "7", "0.07"), (Decimal("-0.32"), "19", "-0.05")],
)
def test_amounts_from_a_gross_price(gross, rate, tax):
    amounts = MoneyAmounts.from_gross(gross, Decimal(rate))

    assert amounts.tax == Decimal(tax)
    assert amounts.gross == round_money(gross)
    assert amounts.gross == amounts.net + amounts.tax


def test_amounts_from_gross_and_tax_round_each_and_take_the_difference_as_net():
    amounts = MoneyAmounts.from_gross_and_tax(4.20 * 1.19, 4.20 * 0.19)  # 4.998 and 0.798

    assert amounts == (Decimal("5.00"), Decimal("4.20"), Decimal("0.80"))
