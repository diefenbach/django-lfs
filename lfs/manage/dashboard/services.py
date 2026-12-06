"""The figures of the management dashboard: what the shop manager has to do and how the shop is going.

Every figure is computed by a few aggregate queries in the database. Days, months and years are the shop's local
ones (``timezone.localtime()``), not UTC.
"""

import datetime
from typing import TypedDict

from django.db.models import Count, Max, Q, QuerySet, Sum
from django.db.models.functions import TruncDate, TruncMonth
from django.utils import timezone
from reviews.models import Review

from lfs.catalog.models import Product
from lfs.marketing.models import OrderRatingMail
from lfs.marketing.utils import get_orders
from lfs.order.models import Order, OrderItem
from lfs.order.settings import (
    CANCELED,
    ORDER_STATES,
    PAID,
    PAYMENT_FAILED,
    PAYMENT_FLAGGED,
    PREPARED,
    SUBMITTED,
)

# Orders the shop manager still has to act on: waiting for payment or for shipping, or with a payment problem.
# Sent, closed and canceled orders are done; custom states (LFS_EXTRA_ORDER_STATES) are not counted, as their
# meaning is unknown here.
OPEN_ORDER_STATES = (SUBMITTED, PAID, PREPARED, PAYMENT_FAILED, PAYMENT_FLAGGED)

# Orders that bring no money: canceled ones, and those whose payment failed or was flagged by the payment provider.
NOT_REVENUE_STATES = (CANCELED, PAYMENT_FAILED, PAYMENT_FLAGGED)

CHART_DAYS = 30
# The line chart of the revenue per day, in SVG user units: one point every CHART_STEP, the best day CHART_PADDING
# below the top edge, a day without revenue CHART_PADDING above the bottom edge.
CHART_STEP = 20
MONTH_CHART_MONTHS = 12
MONTH_CHART_STEP = 48
CHART_HEIGHT = 60
CHART_PADDING = 6
LATEST_ORDERS = 10
TOP_PRODUCTS = 5


class OpenOrders(TypedDict):
    """The number of orders in one open state."""

    state: int
    name: str
    count: int


class Todos(TypedDict):
    """What the shop manager has to do. ``products_out_of_stock`` is None when no product manages its stock."""

    open_orders: list[OpenOrders]
    reviews_to_moderate: int
    products_out_of_stock: int | None
    due_rating_mails: int


class PeriodRevenue(TypedDict):
    """The revenue of a period so far and of the same period of the previous year up to the same moment.

    ``change`` is the difference in whole percent, None when the previous year had no revenue.
    """

    revenue: float
    previous: float
    change: int | None


class AverageOrderValue(TypedDict):
    """The average order value of this year so far and of the previous year up to the same moment, None without
    orders. ``change`` is the difference in whole percent, None when one of them is None."""

    value: float | None
    previous: float | None
    change: int | None


class DayRevenue(TypedDict):
    """The revenue of one of the shop's days and of the same day a year earlier, with its column in the chart: it
    starts at ``x``, its top is at ``y`` and it is ``height`` high; the previous year's line passes the column's
    middle at ``previous_y``."""

    day: datetime.date
    revenue: float
    previous: float
    x: int
    y: int
    height: int
    previous_y: int


class Revenue(TypedDict):
    """How the shop is going: revenue of today, this month and this year, the average order value of this year
    (None without orders) and the revenue per day of the last 30 days against the previous year; ``chart_max`` is the
    revenue at the top of their chart (the best day of both years) and ``chart_half`` the revenue at its middle grid
    line."""

    today: PeriodRevenue
    month: PeriodRevenue
    year: PeriodRevenue
    average_order_value: AverageOrderValue
    days: list[DayRevenue]
    chart_max: float
    chart_half: float


class MonthRevenue(TypedDict):
    """The revenue of one month and of the same month a year earlier, with their columns in the monthly chart: the
    month's group starts at ``x``; ``y`` and ``height`` are this year's column, ``previous_y`` and
    ``previous_height`` the previous year's."""

    month: datetime.date
    revenue: float
    previous: float
    x: int
    y: int
    height: int
    previous_y: int
    previous_height: int


class MonthlyRevenue(TypedDict):
    """The revenue per month of the last 12 months including this one against the previous year, and the revenue at
    the top (``chart_max``, the best month of both) and the middle of the chart."""

    months: list[MonthRevenue]
    chart_max: float
    chart_half: float


class TopProduct(TypedDict):
    """A product and the quantity sold of it. ``name`` is the name it was sold under."""

    product_id: int
    name: str
    quantity: float


def revenue_orders() -> QuerySet[Order]:
    """Returns the orders that count as revenue: all orders except those in ``NOT_REVENUE_STATES``.

    Submitted orders count: with prepayment or invoice an order stays submitted until the money arrives or the
    goods are sent. Custom states count too. Every revenue figure of the dashboard uses this rule.
    """
    return Order.objects.exclude(state__in=NOT_REVENUE_STATES)


def get_todos() -> Todos:
    """Returns what the shop manager has to do: open orders by state, inactive reviews, products with a managed
    stock of zero or less, and closed orders due for a rating mail that got none yet."""
    counts = dict(
        Order.objects.filter(state__in=OPEN_ORDER_STATES)
        .order_by()
        .values("state")
        .annotate(count=Count("id"))
        .values_list("state", "count")
    )
    names = dict(ORDER_STATES)
    stock = Product.objects.aggregate(
        managed=Count("id", filter=Q(manage_stock_amount=True)),
        out=Count("id", filter=Q(manage_stock_amount=True, stock_amount__lte=0)),
    )
    return {
        "open_orders": [
            {"state": state, "name": str(names[state]), "count": counts.get(state, 0)} for state in OPEN_ORDER_STATES
        ],
        "reviews_to_moderate": Review.objects.filter(active=False).count(),
        "products_out_of_stock": stock["out"] if stock["managed"] else None,
        # The orders the rating mail page would send now: due orders without a mail (not "due minus all mails").
        "due_rating_mails": get_orders().exclude(pk__in=OrderRatingMail.objects.values("order_id")).count(),
    }


def _a_year_earlier(moment: datetime.datetime) -> datetime.datetime:
    """The same local moment one year earlier; 29 February becomes 28 February."""
    try:
        return moment.replace(year=moment.year - 1)
    except ValueError:
        return moment.replace(year=moment.year - 1, day=28)


def _change(revenue: float, previous: float) -> int | None:
    return round((revenue - previous) / previous * 100) if previous else None


def _average_order_value(sums: dict[str, float]) -> AverageOrderValue:
    """The average order value of this year and the previous year from the aggregated sums and counts."""
    value = sums["year"] / sums["year_count"] if sums["year_count"] else None
    previous = sums["year_previous"] / sums["year_previous_count"] if sums["year_previous_count"] else None
    change = _change(value, previous) if value is not None and previous is not None else None
    return {"value": value, "previous": previous, "change": change}


def _chart_y(revenue: float, best: float) -> int:
    """The height of a revenue in a chart whose top is ``best``; zero lies on the bottom line."""
    share = revenue / best if best else 0
    return round(CHART_HEIGHT - CHART_PADDING - share * (CHART_HEIGHT - 2 * CHART_PADDING))


def get_revenue() -> Revenue:
    """Returns the revenue (gross order prices of ``revenue_orders``) of today, this month and this year, each with
    the same period of the previous year up to the same moment, the average order value of this year and the
    revenue per day of the last 30 days including today, each against the same date a year earlier (today up to
    the same moment)."""
    now = timezone.localtime()
    then = _a_year_earlier(now)
    starts = {
        "today": now.replace(hour=0, minute=0, second=0, microsecond=0),
        "month": now.replace(day=1, hour=0, minute=0, second=0, microsecond=0),
        "year": now.replace(month=1, day=1, hour=0, minute=0, second=0, microsecond=0),
    }
    aggregates = {}
    for period, start in starts.items():
        aggregates[period] = Sum("price", filter=Q(created__gte=start, created__lte=now), default=0.0)
        aggregates[f"{period}_previous"] = Sum(
            "price", filter=Q(created__gte=_a_year_earlier(start), created__lte=then), default=0.0
        )
    aggregates["year_count"] = Count("id", filter=Q(created__gte=starts["year"], created__lte=now))
    aggregates["year_previous_count"] = Count(
        "id", filter=Q(created__gte=_a_year_earlier(starts["year"]), created__lte=then)
    )
    sums = revenue_orders().aggregate(**aggregates)

    periods = {
        period: PeriodRevenue(
            revenue=sums[period],
            previous=sums[f"{period}_previous"],
            change=_change(sums[period], sums[f"{period}_previous"]),
        )
        for period in starts
    }

    first_day = starts["today"] - datetime.timedelta(days=CHART_DAYS - 1)
    per_day = dict(
        revenue_orders()
        .filter(
            Q(created__gte=_a_year_earlier(first_day), created__lte=then) | Q(created__gte=first_day, created__lte=now)
        )
        .annotate(day=TruncDate("created", tzinfo=timezone.get_current_timezone()))
        .order_by()
        .values("day")
        .annotate(revenue=Sum("price"))
        .values_list("day", "revenue")
    )
    rows = []
    for offset in range(CHART_DAYS):
        day = first_day + datetime.timedelta(days=offset)
        rows.append((day.date(), per_day.get(day.date(), 0.0), per_day.get(_a_year_earlier(day).date(), 0.0)))
    best = max(max(revenue, previous) for _, revenue, previous in rows)
    days: list[DayRevenue] = [
        {
            "day": day,
            "revenue": revenue,
            "previous": previous,
            "x": offset * CHART_STEP,
            "y": _chart_y(revenue, best),
            "height": CHART_HEIGHT - CHART_PADDING - _chart_y(revenue, best),
            "previous_y": _chart_y(previous, best),
        }
        for offset, (day, revenue, previous) in enumerate(rows)
    ]

    return {
        "today": periods["today"],
        "month": periods["month"],
        "year": periods["year"],
        "average_order_value": _average_order_value(sums),
        "days": days,
        "chart_max": best,
        "chart_half": best / 2,
    }


def _add_months(day: datetime.date, months: int) -> datetime.date:
    """The first day of the month ``months`` after (or before, if negative) the month of ``day``."""
    index = day.year * 12 + day.month - 1 + months
    return datetime.date(index // 12, index % 12 + 1, 1)


def get_monthly_revenue() -> MonthlyRevenue:
    """Returns the revenue per month of the last 12 months including this one, each against the same month of the
    previous year. This month runs up to now and is compared with the same month a year earlier up to the same
    moment, like the revenue tiles; all other months are whole months."""
    now = timezone.localtime()
    then = _a_year_earlier(now)
    this_month = now.date().replace(day=1)
    first_month = _add_months(this_month, 1 - MONTH_CHART_MONTHS)
    start = now.replace(
        year=first_month.year, month=first_month.month, day=1, hour=0, minute=0, second=0, microsecond=0
    )
    per_month = dict(
        revenue_orders()
        .filter(Q(created__gte=_a_year_earlier(start), created__lte=then) | Q(created__gte=start, created__lte=now))
        .annotate(month=TruncMonth("created", tzinfo=timezone.get_current_timezone()))
        .order_by()
        .values("month")
        .annotate(revenue=Sum("price"))
        .values_list("month", "revenue")
    )
    per_month = {
        (month.date() if isinstance(month, datetime.datetime) else month): revenue
        for month, revenue in per_month.items()
    }
    rows = []
    for offset in range(MONTH_CHART_MONTHS):
        month = _add_months(first_month, offset)
        rows.append((month, per_month.get(month, 0.0), per_month.get(_add_months(month, -12), 0.0)))
    best = max(max(revenue, previous) for _, revenue, previous in rows)
    months: list[MonthRevenue] = [
        {
            "month": month,
            "revenue": revenue,
            "previous": previous,
            "x": offset * MONTH_CHART_STEP,
            "y": _chart_y(revenue, best),
            "height": CHART_HEIGHT - CHART_PADDING - _chart_y(revenue, best),
            "previous_y": _chart_y(previous, best),
            "previous_height": CHART_HEIGHT - CHART_PADDING - _chart_y(previous, best),
        }
        for offset, (month, revenue, previous) in enumerate(rows)
    ]
    return {
        "months": months,
        "chart_max": best,
        "chart_half": best / 2,
    }


def get_latest_orders() -> QuerySet[Order]:
    """Returns the 10 newest orders with only the fields the dashboard shows (no customer data)."""
    return Order.objects.only("id", "number", "created", "price", "state").order_by("-created")[:LATEST_ORDERS]


def get_top_products() -> list[TopProduct]:
    """Returns the 5 products sold most often (by quantity) in revenue orders of the last 30 days including today.

    Products sold in the same quantity are ordered by name. Order items whose product was deleted are left out.
    """
    first_day = timezone.localtime().replace(hour=0, minute=0, second=0, microsecond=0) - datetime.timedelta(
        days=CHART_DAYS - 1
    )
    rows = (
        OrderItem.objects.filter(order__in=revenue_orders().filter(created__gte=first_day), product__isnull=False)
        .values("product_id")
        .annotate(name=Max("product_name"), quantity=Sum("product_amount"))
        .order_by("-quantity", "name")[:TOP_PRODUCTS]
    )
    return [{"product_id": r["product_id"], "name": r["name"], "quantity": r["quantity"]} for r in rows]
