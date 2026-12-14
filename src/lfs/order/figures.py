"""Revenue and order figures of the shop: the revenue and average order value of a period against the same period a
year earlier, and the products sold most.

Periods are calendar days in the shop's time zone (``TIME_ZONE``), both days included. The management dashboard
and add-ons compute their figures with these functions, so they agree.
"""

import datetime
from decimal import Decimal
from typing import TypedDict

from django.db.models import Count, Max, Q, QuerySet, Sum

from lfs.core.money import round_money
from lfs.core.utils import day_range
from lfs.order.models import Order, OrderItem
from lfs.order.settings import CANCELED, PAYMENT_FAILED, PAYMENT_FLAGGED

# Orders that bring no money: canceled ones, and those whose payment failed or was flagged by the payment provider.
NOT_REVENUE_STATES = (CANCELED, PAYMENT_FAILED, PAYMENT_FLAGGED)

TOP_PRODUCTS = 5


class PeriodRevenue(TypedDict):
    """The revenue of a period and of the same period of the previous year.

    ``change`` is the difference in whole percent, None when the previous year had no revenue.
    """

    revenue: Decimal
    previous: Decimal
    change: int | None


class AverageOrderValue(TypedDict):
    """The average order value of a period and of the same period of the previous year, None without orders.
    ``change`` is the difference in whole percent, None when one of them is None."""

    value: Decimal | None
    previous: Decimal | None
    change: int | None


class TopProduct(TypedDict):
    """A product and the quantity sold of it. ``name`` is the name it was sold under."""

    product_id: int
    name: str
    quantity: Decimal


def revenue_orders() -> QuerySet[Order]:
    """Returns the orders that count as revenue: all orders except those in ``NOT_REVENUE_STATES``.

    Submitted orders count: with prepayment or invoice an order stays submitted until the money arrives or the
    goods are sent. Custom states count too. Every revenue figure uses this rule.
    """
    return Order.objects.exclude(state__in=NOT_REVENUE_STATES)


def a_year_earlier[D: (datetime.date, datetime.datetime)](moment: D) -> D:
    """Returns the same day or local moment one year earlier; 29 February becomes 28 February."""
    try:
        return moment.replace(year=moment.year - 1)
    except ValueError:
        return moment.replace(year=moment.year - 1, day=28)


def percent_change(value: Decimal | int, previous: Decimal | int) -> int | None:
    """Returns the change from ``previous`` to ``value`` in whole percent, None when ``previous`` is zero."""
    return round((value - previous) / previous * 100) if previous else None


def _periods(start: datetime.date, end: datetime.date, until: datetime.datetime | None) -> tuple[Q, Q]:
    """The filters of the orders created in the period and in the same period a year earlier."""
    this_start, this_end = day_range(start, end)
    previous_start, previous_end = day_range(a_year_earlier(start), a_year_earlier(end))
    this_year = Q(created__gte=this_start, created__lt=this_end)
    previous_year = Q(created__gte=previous_start, created__lt=previous_end)
    if until is not None:
        this_year &= Q(created__lte=until)
        previous_year &= Q(created__lte=a_year_earlier(until))
    return this_year, previous_year


def get_period_revenue(
    start: datetime.date, end: datetime.date, until: datetime.datetime | None = None
) -> PeriodRevenue:
    """Returns the revenue (gross order prices of ``revenue_orders``) of the days ``start`` to ``end`` and of the
    same days a year earlier.

    With ``until`` the period ends at that moment and the previous year at the same moment a year earlier, so that
    a period that is not over yet is compared fairly (the dashboard passes the current moment).
    """
    this_year, previous_year = _periods(start, end, until)
    sums = revenue_orders().aggregate(
        revenue=Sum("price", filter=this_year, default=Decimal("0.00")),
        previous=Sum("price", filter=previous_year, default=Decimal("0.00")),
    )
    return {
        "revenue": sums["revenue"],
        "previous": sums["previous"],
        "change": percent_change(sums["revenue"], sums["previous"]),
    }


def get_average_order_value(
    start: datetime.date, end: datetime.date, until: datetime.datetime | None = None
) -> AverageOrderValue:
    """Returns the average order value of ``revenue_orders`` of the days ``start`` to ``end`` and of the same days a
    year earlier; ``until`` ends both as in ``get_period_revenue``."""
    this_year, previous_year = _periods(start, end, until)
    sums = revenue_orders().aggregate(
        value=Sum("price", filter=this_year, default=Decimal("0.00")),
        count=Count("id", filter=this_year),
        previous=Sum("price", filter=previous_year, default=Decimal("0.00")),
        previous_count=Count("id", filter=previous_year),
    )
    value = round_money(sums["value"] / sums["count"]) if sums["count"] else None
    previous = round_money(sums["previous"] / sums["previous_count"]) if sums["previous_count"] else None
    change = percent_change(value, previous) if value is not None and previous is not None else None
    return {"value": value, "previous": previous, "change": change}


def get_top_products(start: datetime.date, end: datetime.date, limit: int = TOP_PRODUCTS) -> list[TopProduct]:
    """Returns the ``limit`` products sold most often (by quantity) in revenue orders of the days ``start`` to
    ``end``.

    Products sold in the same quantity are ordered by name. Order items whose product was deleted are left out.
    """
    start_dt, end_dt = day_range(start, end)
    rows = (
        OrderItem.objects.filter(
            order__in=revenue_orders().filter(created__gte=start_dt, created__lt=end_dt), product__isnull=False
        )
        .values("product_id")
        .annotate(name=Max("product_name"), quantity=Sum("product_amount"))
        .order_by("-quantity", "name")[:limit]
    )
    return [{"product_id": r["product_id"], "name": r["name"], "quantity": r["quantity"]} for r in rows]
