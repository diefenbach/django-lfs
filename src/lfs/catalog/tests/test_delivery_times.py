"""Delivery times: converting between hours, days, weeks and months, adding two delivery times, choosing a reasonable
unit, rounding, subtracting days, and the text a customer reads."""

import pytest

from lfs.catalog.models import DeliveryTime
from lfs.catalog.settings import (
    DELIVERY_TIME_UNIT_DAYS as DAYS,
    DELIVERY_TIME_UNIT_HOURS as HOURS,
    DELIVERY_TIME_UNIT_MONTHS as MONTHS,
    DELIVERY_TIME_UNIT_WEEKS as WEEKS,
)


def one_to_three(unit) -> DeliveryTime:
    return DeliveryTime(min=1, max=3, unit=unit)


def as_tuple(delivery_time: DeliveryTime) -> tuple:
    return (delivery_time.min, delivery_time.max, delivery_time.unit)


@pytest.mark.parametrize(
    "unit, hours, days, weeks, months",
    [
        (HOURS, (1, 3), (1 / 24, 3 / 24), (1 / 168, 3 / 168), (0, 0)),
        (DAYS, (24, 72), (1, 3), (1 / 7, 3 / 7), (0, 0)),
        (WEEKS, (168, 504), (7, 21), (1, 3), (0, 0)),
        (MONTHS, (720, 2160), (30, 90), (4, 12), (1, 3)),  # a month counts as 30 days
    ],
)
def test_converts_between_units(unit, hours, days, weeks, months):
    delivery_time = one_to_three(unit)

    assert as_tuple(delivery_time.as_hours()) == (*hours, HOURS)
    assert as_tuple(delivery_time.as_days()) == (*days, DAYS)
    assert as_tuple(delivery_time.as_weeks()) == (*weeks, WEEKS)
    assert as_tuple(delivery_time.as_months()) == (*months, MONTHS)


@pytest.mark.parametrize("unit", [HOURS, DAYS, WEEKS, MONTHS])
def test_adding_the_same_unit_keeps_the_unit(unit):
    assert as_tuple(one_to_three(unit) + one_to_three(unit)) == (2, 6, unit)


@pytest.mark.parametrize(
    "first, second, expected",
    [
        (HOURS, DAYS, (25, 75)),
        (DAYS, WEEKS, (192, 576)),
        (WEEKS, MONTHS, (888, 2664)),
        (MONTHS, HOURS, (721, 2163)),
    ],
)
def test_adding_different_units_counts_in_hours(first, second, expected):
    assert as_tuple(one_to_three(first) + one_to_three(second)) == (*expected, HOURS)
    assert as_tuple(one_to_three(second) + one_to_three(first)) == (*expected, HOURS)


@pytest.mark.parametrize(
    "given, expected",
    [
        ((24, 48, HOURS), (24, 48, HOURS)),
        ((96, 120, HOURS), (4, 5, DAYS)),
        ((7, 14, DAYS), (1, 2, WEEKS)),
        ((6, 10, WEEKS), (1, 2, MONTHS)),
    ],
)
def test_chooses_a_reasonable_unit(given, expected):
    assert as_tuple(DeliveryTime(min=given[0], max=given[1], unit=given[2]).as_reasonable_unit()) == expected


@pytest.mark.parametrize("given, expected", [((1.1, 2.1), (1, 2)), ((1.5, 2.5), (2, 3)), ((1.6, 2.6), (2, 3))])
def test_rounds_half_up(given, expected):
    assert as_tuple(DeliveryTime(min=given[0], max=given[1], unit=HOURS).round()) == (*expected, HOURS)


@pytest.mark.parametrize(
    "given, days, expected",
    [
        ((48, 72, HOURS), 1, (24, 48, HOURS)),
        ((5, 6, DAYS), 1, (4, 5, DAYS)),
        ((5, 6, WEEKS), 7, (4, 5, WEEKS)),
        ((5, 6, MONTHS), 30, (4, 5, MONTHS)),
    ],
)
def test_subtracts_days_in_its_own_unit(given, days, expected):
    assert as_tuple(DeliveryTime(min=given[0], max=given[1], unit=given[2]).subtract_days(days)) == expected


@pytest.mark.parametrize(
    "unit, single, plural",
    [(HOURS, "hour", "hours"), (DAYS, "day", "days"), (WEEKS, "week", "weeks"), (MONTHS, "month", "months")],
)
def test_the_text_shows_one_value_or_a_range(unit, single, plural):
    def text(low, high):
        return DeliveryTime(min=low, max=high, unit=unit).as_string()

    assert (text(0, 1), text(1, 1), text(2, 2), text(2, 3)) == (
        f"1 {single}",
        f"1 {single}",
        f"2 {plural}",
        f"2-3 {plural}",
    )
