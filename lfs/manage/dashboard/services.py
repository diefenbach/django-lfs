"""The figures of the management dashboard: what the shop manager has to do and how the shop is going.

Every figure is computed by a few aggregate queries in the database. Days, months and years are the shop's local
ones (``timezone.localtime()``), not UTC.
"""

import datetime
from typing import Literal, TypedDict

from django.contrib.contenttypes.models import ContentType
from django.db.models import Count, Max, Q, QuerySet, Sum
from django.db.models.functions import TruncDate, TruncMonth
from django.utils import timezone
from django.utils.translation import gettext as _
from django.utils.translation import ngettext
from reviews.models import Review

from lfs.catalog.models import Product
from lfs.catalog.settings import PRODUCT_WITH_VARIANTS
from lfs.customer.models import Customer
from lfs.marketing.models import OrderRatingMail
from lfs.marketing.utils import get_orders
from lfs.order.models import Order, OrderItem
from lfs.manage.products.services import listed_out_of_stock
import lfs.order.settings
from lfs.order.settings import CANCELED, PAYMENT_FAILED, PAYMENT_FLAGGED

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
LATEST_REVIEWS = 5
SHELF_WARMERS = 5
SHELF_WARMER_DAYS = 90
LOW_STOCK = 10


class OpenOrders(TypedDict):
    """The number of orders in one open state."""

    state: int
    name: str
    count: int


class Task(TypedDict):
    """Something the shop manager has to do today: ``key`` names its kind, ``text`` says how many there are."""

    key: Literal["orders", "reviews", "rating-mails", "out-of-stock"]
    text: str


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
    """The revenue of one of the shop's days and of the same day a year earlier, with their columns in the chart: the
    day's group starts at ``x``; ``y`` and ``height`` are this year's column, ``previous_y`` and ``previous_height``
    the previous year's. ``change`` is the difference in whole percent, None when the previous year had no revenue
    that day."""

    day: datetime.date
    revenue: float
    previous: float
    change: int | None
    x: int
    y: int
    height: int
    previous_y: int
    previous_height: int


class DailyRevenue(TypedDict):
    """The revenue per day of the last 30 days against the previous year; ``chart_max`` is the revenue at the top of
    their chart (the best day of both years) and ``chart_half`` the revenue at its middle grid line."""

    days: list[DayRevenue]
    chart_max: float
    chart_half: float


class DayOrders(TypedDict):
    """The number of orders of one of the shop's days and of the same date a year earlier, with their columns in the
    chart: the day's group starts at ``x``; ``y`` and ``height`` are this year's column, ``previous_y`` and
    ``previous_height`` the previous year's. ``change`` is the difference in whole percent, None when the previous
    year had no orders that day."""

    day: datetime.date
    orders: int
    previous: int
    change: int | None
    x: int
    y: int
    height: int
    previous_y: int
    previous_height: int


class DailyOrders(TypedDict):
    """The orders per day of the last 30 days against the previous year; ``chart_max`` is the number at the top of
    their chart (the best day of both years) and ``chart_half`` the number at its middle grid line."""

    days: list[DayOrders]
    chart_max: int
    chart_half: float


class MonthRevenue(TypedDict):
    """The revenue of one month and of the same month a year earlier, with their columns in the monthly chart: the
    month's group starts at ``x``; ``y`` and ``height`` are this year's column, ``previous_y`` and
    ``previous_height`` the previous year's. ``change`` is the difference in whole percent, None when the previous
    year had no revenue in that month."""

    month: datetime.date
    revenue: float
    previous: float
    change: int | None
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


class LatestReview(TypedDict):
    """A review without the reviewer's data: when it was written, its score, whether it is active and the name of the
    reviewed product (None when it reviews something else or the product is gone)."""

    review_id: int
    created: datetime.datetime
    score: float
    active: bool
    product: str | None


class ShelfWarmer(TypedDict):
    """A product in stock that did not sell lately: its stock amount and when it sold last (None when never)."""

    product_id: int
    name: str
    stock: float
    last_sold: datetime.datetime | None


class LowStockProduct(TypedDict):
    """A product whose stock runs low, and its stock amount."""

    product_id: int
    name: str
    stock: float


def revenue_orders() -> QuerySet[Order]:
    """Returns the orders that count as revenue: all orders except those in ``NOT_REVENUE_STATES``.

    Submitted orders count: with prepayment or invoice an order stays submitted until the money arrives or the
    goods are sent. Custom states count too. Every revenue figure of the dashboard uses this rule.
    """
    return Order.objects.exclude(state__in=NOT_REVENUE_STATES)


def get_open_orders() -> list[OpenOrders]:
    """Returns the number of orders in each of the ``OPEN_ORDER_STATES``, in that order, zero included."""
    open_states = lfs.order.settings.OPEN_ORDER_STATES
    counts = dict(
        Order.objects.filter(state__in=open_states)
        .order_by()
        .values("state")
        .annotate(count=Count("id"))
        .values_list("state", "count")
    )
    names = dict(lfs.order.settings.ORDER_STATES)
    return [{"state": state, "name": str(names[state]), "count": counts.get(state, 0)} for state in open_states]


def get_reviews_to_moderate() -> int:
    """Returns the number of reviews that are not active yet."""
    return Review.objects.filter(active=False).count()


def get_products_out_of_stock() -> int | None:
    """Returns the number of products out of stock as the product list filtered by them shows them (a product with
    variants once when one of its variants is out of stock), or None when no product manages its stock."""
    stock = Product.objects.aggregate(
        managed=Count("id", filter=Q(manage_stock_amount=True)),
        out=Count("id", filter=listed_out_of_stock()),
    )
    return stock["out"] if stock["managed"] else None


def get_due_rating_mails() -> int:
    """Returns the number of closed orders due for a rating mail that got none yet."""
    # The orders the rating mail page would send now: due orders without a mail (not "due minus all mails").
    return get_orders().exclude(pk__in=OrderRatingMail.objects.values("order_id")).count()


def _a_year_earlier(moment: datetime.datetime) -> datetime.datetime:
    """The same local moment one year earlier; 29 February becomes 28 February."""
    try:
        return moment.replace(year=moment.year - 1)
    except ValueError:
        return moment.replace(year=moment.year - 1, day=28)


def _change(revenue: float, previous: float) -> int | None:
    return round((revenue - previous) / previous * 100) if previous else None


def _chart_y(revenue: float, best: float) -> int:
    """The height of a revenue in a chart whose top is ``best``; zero lies on the bottom line."""
    share = revenue / best if best else 0
    return round(CHART_HEIGHT - CHART_PADDING - share * (CHART_HEIGHT - 2 * CHART_PADDING))


def _period_start(now: datetime.datetime, period: Literal["today", "month", "year"]) -> datetime.datetime:
    """The local start of today, this month or this year."""
    start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    if period == "today":
        return start
    if period == "month":
        return start.replace(day=1)
    return start.replace(month=1, day=1)


def get_period_revenue(period: Literal["today", "month", "year"]) -> PeriodRevenue:
    """Returns the revenue (gross order prices of ``revenue_orders``) of today, this month or this year so far,
    with the same period of the previous year up to the same moment."""
    now = timezone.localtime()
    then = _a_year_earlier(now)
    start = _period_start(now, period)
    sums = revenue_orders().aggregate(
        revenue=Sum("price", filter=Q(created__gte=start, created__lte=now), default=0.0),
        previous=Sum("price", filter=Q(created__gte=_a_year_earlier(start), created__lte=then), default=0.0),
    )
    return {
        "revenue": sums["revenue"],
        "previous": sums["previous"],
        "change": _change(sums["revenue"], sums["previous"]),
    }


def get_average_order_value() -> AverageOrderValue:
    """Returns the average order value of ``revenue_orders`` of this year so far and of the previous year up to the
    same moment."""
    now = timezone.localtime()
    then = _a_year_earlier(now)
    start = _period_start(now, "year")
    this_year = Q(created__gte=start, created__lte=now)
    previous_year = Q(created__gte=_a_year_earlier(start), created__lte=then)
    sums = revenue_orders().aggregate(
        year=Sum("price", filter=this_year, default=0.0),
        year_count=Count("id", filter=this_year),
        previous=Sum("price", filter=previous_year, default=0.0),
        previous_count=Count("id", filter=previous_year),
    )
    value = sums["year"] / sums["year_count"] if sums["year_count"] else None
    previous = sums["previous"] / sums["previous_count"] if sums["previous_count"] else None
    change = _change(value, previous) if value is not None and previous is not None else None
    return {"value": value, "previous": previous, "change": change}


def get_daily_revenue() -> DailyRevenue:
    """Returns the revenue (gross order prices of ``revenue_orders``) per day of the last 30 days including today,
    each against the same date a year earlier (today up to the same moment), with the columns of their chart."""
    now = timezone.localtime()
    then = _a_year_earlier(now)
    first_day = _period_start(now, "today") - datetime.timedelta(days=CHART_DAYS - 1)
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
            "change": _change(revenue, previous),
            "x": offset * CHART_STEP,
            "y": _chart_y(revenue, best),
            "height": CHART_HEIGHT - CHART_PADDING - _chart_y(revenue, best),
            "previous_y": _chart_y(previous, best),
            "previous_height": CHART_HEIGHT - CHART_PADDING - _chart_y(previous, best),
        }
        for offset, (day, revenue, previous) in enumerate(rows)
    ]
    return {"days": days, "chart_max": best, "chart_half": best / 2}


def get_daily_orders() -> DailyOrders:
    """Returns the number of ``revenue_orders`` per day of the last 30 days including today, each against the same
    date a year earlier (today up to the same moment), with the columns of their chart."""
    now = timezone.localtime()
    first_day = _period_start(now, "today") - datetime.timedelta(days=CHART_DAYS - 1)
    per_day = dict(
        revenue_orders()
        .filter(
            Q(created__gte=_a_year_earlier(first_day), created__lte=_a_year_earlier(now))
            | Q(created__gte=first_day, created__lte=now)
        )
        .annotate(day=TruncDate("created", tzinfo=timezone.get_current_timezone()))
        .order_by()
        .values("day")
        .annotate(orders=Count("id"))
        .values_list("day", "orders")
    )
    rows = []
    for offset in range(CHART_DAYS):
        day = first_day + datetime.timedelta(days=offset)
        rows.append((day.date(), per_day.get(day.date(), 0), per_day.get(_a_year_earlier(day).date(), 0)))
    best = max(max(orders, previous) for _, orders, previous in rows)
    days: list[DayOrders] = [
        {
            "day": day,
            "orders": orders,
            "previous": previous,
            "change": _change(orders, previous),
            "x": offset * CHART_STEP,
            "y": _chart_y(orders, best),
            "height": CHART_HEIGHT - CHART_PADDING - _chart_y(orders, best),
            "previous_y": _chart_y(previous, best),
            "previous_height": CHART_HEIGHT - CHART_PADDING - _chart_y(previous, best),
        }
        for offset, (day, orders, previous) in enumerate(rows)
    ]
    return {"days": days, "chart_max": best, "chart_half": best / 2}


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
            "change": _change(revenue, previous),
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


def get_new_customers() -> int:
    """Returns the number of customers who registered in the last 30 days including today (anonymous customers,
    who never registered, are not counted)."""
    first_day = timezone.localtime().replace(hour=0, minute=0, second=0, microsecond=0) - datetime.timedelta(
        days=CHART_DAYS - 1
    )
    return Customer.objects.filter(user__date_joined__gte=first_day).values("user").distinct().count()


def get_latest_orders() -> QuerySet[Order]:
    """Returns the 10 newest orders with only the fields the dashboard shows (no customer data)."""
    return Order.objects.only("id", "number", "created", "price", "state").order_by("-created")[:LATEST_ORDERS]


def get_latest_reviews() -> list[LatestReview]:
    """Returns the 5 newest reviews, active or not, newest first, with the names of their products (two queries)."""
    rows = list(
        Review.objects.order_by("-creation_date", "-pk").values(
            "pk", "creation_date", "score", "active", "content_type_id", "content_id"
        )[:LATEST_REVIEWS]
    )
    product_type = ContentType.objects.get_for_model(Product).pk
    names = dict(
        Product.objects.filter(
            pk__in=[row["content_id"] for row in rows if row["content_type_id"] == product_type]
        ).values_list("pk", "name")
    )
    return [
        {
            "review_id": row["pk"],
            "created": row["creation_date"],
            "score": row["score"],
            "active": row["active"],
            "product": names.get(row["content_id"]) if row["content_type_id"] == product_type else None,
        }
        for row in rows
    ]


def get_shelf_warmers() -> list[ShelfWarmer]:
    """Returns the 5 products with the most stock that no revenue order of the last 90 days contains, most stock first
    (then by name).

    Only active products and variants that manage their stock, have some, and exist for 90 days at least (a new
    product has not had the time to sell); products with variants count through their variants.
    """
    since = timezone.now() - datetime.timedelta(days=SHELF_WARMER_DAYS)
    sold_lately = OrderItem.objects.filter(
        order__in=revenue_orders().filter(created__gte=since), product__isnull=False
    ).values("product_id")
    products = (
        Product.objects.filter(active=True, manage_stock_amount=True, stock_amount__gt=0, creation_date__lte=since)
        .exclude(sub_type=PRODUCT_WITH_VARIANTS)
        .exclude(pk__in=sold_lately)
        .annotate(last_sold=Max("orderitem__order__created", filter=~Q(orderitem__order__state__in=NOT_REVENUE_STATES)))
        .select_related("parent")
        .order_by("-stock_amount", "name")[:SHELF_WARMERS]
    )
    return [
        {"product_id": p.pk, "name": p.get_name(), "stock": p.stock_amount, "last_sold": p.last_sold} for p in products
    ]


def get_low_stock(threshold: int) -> list[LowStockProduct]:
    """Returns the 10 products with the least stock among those with a stock amount above zero and up to
    ``threshold``, least first (then by name).

    Only active products and variants that manage their stock; products out of stock are left out (the tile "Out of
    stock" counts them), and products with variants count through their variants.
    """
    products = (
        Product.objects.filter(active=True, manage_stock_amount=True, stock_amount__gt=0, stock_amount__lte=threshold)
        .exclude(sub_type=PRODUCT_WITH_VARIANTS)
        .select_related("parent")
        .order_by("stock_amount", "name")[:LOW_STOCK]
    )
    return [{"product_id": p.pk, "name": p.get_name(), "stock": p.stock_amount} for p in products]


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


def get_salutation() -> str:
    """The greeting for the shop's local time of day: good morning from 5:00, good afternoon from 11:00, good
    evening from 18:00 (and through the night)."""
    hour = timezone.localtime().hour
    if 5 <= hour < 11:
        return _("Good morning")
    if 11 <= hour < 18:
        return _("Good afternoon")
    return _("Good evening")


def get_todays_tasks() -> list[Task]:
    """What the shop manager has to do, one task for each kind there is: open orders, reviews to moderate, due rating
    mails and products out of stock (only when a product manages its stock). The greeting tile links each kind to
    the list of its things by ``key``."""
    orders = sum(state["count"] for state in get_open_orders())
    reviews = get_reviews_to_moderate()
    mails = get_due_rating_mails()
    out_of_stock = get_products_out_of_stock() or 0
    lines = [
        ("orders", orders, ngettext("%(count)s order to process", "%(count)s orders to process", orders)),
        ("reviews", reviews, ngettext("%(count)s review to moderate", "%(count)s reviews to moderate", reviews)),
        ("rating-mails", mails, ngettext("%(count)s rating mail is due", "%(count)s rating mails are due", mails)),
        (
            "out-of-stock",
            out_of_stock,
            ngettext("%(count)s product is out of stock", "%(count)s products are out of stock", out_of_stock),
        ),
    ]
    return [{"key": key, "text": text % {"count": count}} for key, count, text in lines if count]
