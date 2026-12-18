"""The figures of the management dashboard: what the shop manager has to do and how the shop is going.

The figures of the shop itself (revenue, top products, stock) live in ``lfs.order.figures`` and
``lfs.catalog.stock``; this module adds the charts, tasks and lists only the dashboard shows. Every figure is computed
by a few aggregate queries in the database. Days, months and years are the shop's local ones
(``timezone.localtime()``), not UTC.
"""

import datetime
from decimal import Decimal
from typing import Literal, TypedDict

from django.contrib.contenttypes.models import ContentType
from django.db.models import Count, Max, Q, QuerySet, Sum
from django.db.models.functions import TruncDate, TruncMonth
from django.utils import timezone
from django.utils.translation import npgettext, pgettext
from reviews.models import Review

from lfs.catalog.models import BackInStockSubscription, Product
from lfs.catalog import stock
from lfs.core.models import Shop
from lfs.core.templatetags.lfs_seo_tags import variant_name
from lfs.customer.models import Customer
from lfs.marketing.models import OrderRatingMail
from lfs.marketing.utils import get_orders_due_for_rating_mail
from lfs.order.figures import a_year_earlier, percent_change, revenue_orders
from lfs.order.models import Order
import lfs.order.settings
from lfs.manage.order_states import order_states

ZERO = Decimal("0.00")
"""The revenue of a day or month without orders."""

CHART_DAYS = 30
# The line chart of the revenue per day, in SVG user units: one point every CHART_STEP, the best day CHART_PADDING
# below the top edge, a day without revenue CHART_PADDING above the bottom edge.
CHART_STEP = 20
MONTH_CHART_MONTHS = 12
MONTH_CHART_STEP = 48
CHART_HEIGHT = 60
CHART_PADDING = 6
LATEST_ORDERS = 10
LATEST_REVIEWS = 5


class OpenOrders(TypedDict):
    """The number of orders in one open state."""

    state: int
    name: str
    count: int


class Task(TypedDict):
    """Something the shop manager has to do today: ``key`` names its kind, ``text`` says how many there are."""

    key: Literal["orders", "reviews", "rating-mails", "out-of-stock"]
    text: str


class DayRevenue(TypedDict):
    """The revenue of one of the shop's days and of the same day a year earlier, with their columns in the chart: the
    day's group starts at ``x``; ``y`` and ``height`` are this year's column, ``previous_y`` and ``previous_height``
    the previous year's. ``change`` is the difference in whole percent, None when the previous year had no revenue
    that day."""

    day: datetime.date
    revenue: Decimal
    previous: Decimal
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
    chart_max: Decimal
    chart_half: Decimal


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
    revenue: Decimal
    previous: Decimal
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
    chart_max: Decimal
    chart_half: Decimal


class LatestReview(TypedDict):
    """A review without the reviewer's data: when it was written, its score, whether it is active and the name of the
    reviewed product (None when it reviews something else or the product is gone)."""

    review_id: int
    created: datetime.datetime
    score: float
    active: bool
    product: str | None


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
    names = dict(order_states())
    return [{"state": state, "name": str(names[state]), "count": counts.get(state, 0)} for state in open_states]


def get_reviews_to_moderate() -> int:
    """Returns the number of reviews that are not active yet."""
    return Review.objects.filter(active=False).count()


class WaitedForProduct(TypedDict):
    """A product customers wait for with a confirmed back-in-stock notification, and how many of them."""

    product_id: int
    name: str
    count: int


class BackInStockWaiting(TypedDict):
    """The confirmed back-in-stock notifications that wait, and the products waited for most."""

    count: int
    products: list[WaitedForProduct]


def get_back_in_stock_waiting(limit: int = 5) -> BackInStockWaiting:
    """Returns the number of waiting back-in-stock notifications (confirmed, not yet notified) and the ``limit``
    products with the most of them (by number, then by name), each named as the shop names it (a variant with its
    properties)."""
    confirmed = BackInStockSubscription.objects.filter(confirmed__isnull=False, notified__isnull=True)
    top = list(confirmed.values("product").annotate(n=Count("id")).order_by("-n", "product__name", "product")[:limit])
    products = Product.objects.select_related("parent").in_bulk([row["product"] for row in top])
    return {
        "count": confirmed.count(),
        "products": [
            {"product_id": row["product"], "name": variant_name(products[row["product"]]), "count": row["n"]}
            for row in top
        ],
    }


class SentRatingMails(TypedDict):
    """How many rating mails went out today (in the shop's time zone) and when the last one went out (None if
    never)."""

    today: int
    last: datetime.datetime | None


def get_sent_rating_mails() -> SentRatingMails:
    """Returns the rating mails sent today and the time of the last one."""
    start_of_today = timezone.localtime().replace(hour=0, minute=0, second=0, microsecond=0)
    return OrderRatingMail.objects.aggregate(
        today=Count("pk", filter=Q(send_date__gte=start_of_today)), last=Max("send_date")
    )  # type: ignore[return-value]


def get_due_rating_mails(shop: Shop) -> int:
    """Returns the number of orders due for a rating mail that got none yet, by the shop's order states, delay and
    maximum age."""
    return get_orders_due_for_rating_mail(shop).count()


def _chart_y(revenue: Decimal | int, best: Decimal | int) -> int:
    """The height of a revenue in a chart whose top is ``best``; zero lies on the bottom line."""
    share = revenue / best if best else 0
    return round(CHART_HEIGHT - CHART_PADDING - share * (CHART_HEIGHT - 2 * CHART_PADDING))


def period_start(now: datetime.datetime, period: Literal["today", "month", "year"]) -> datetime.datetime:
    """Returns the local start of today, this month or this year of the local moment ``now``."""
    start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    if period == "today":
        return start
    if period == "month":
        return start.replace(day=1)
    return start.replace(month=1, day=1)


def get_daily_revenue() -> DailyRevenue:
    """Returns the revenue (gross order prices of ``revenue_orders``) per day of the last 30 days including today,
    each against the same date a year earlier (today up to the same moment), with the columns of their chart."""
    now = timezone.localtime()
    then = a_year_earlier(now)
    first_day = period_start(now, "today") - datetime.timedelta(days=CHART_DAYS - 1)
    per_day = dict(
        revenue_orders()
        .filter(
            Q(created__gte=a_year_earlier(first_day), created__lte=then) | Q(created__gte=first_day, created__lte=now)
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
        rows.append((day.date(), per_day.get(day.date(), ZERO), per_day.get(a_year_earlier(day).date(), ZERO)))
    best = max(max(revenue, previous) for _, revenue, previous in rows)
    days: list[DayRevenue] = [
        {
            "day": day,
            "revenue": revenue,
            "previous": previous,
            "change": percent_change(revenue, previous),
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
    first_day = period_start(now, "today") - datetime.timedelta(days=CHART_DAYS - 1)
    per_day = dict(
        revenue_orders()
        .filter(
            Q(created__gte=a_year_earlier(first_day), created__lte=a_year_earlier(now))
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
        rows.append((day.date(), per_day.get(day.date(), 0), per_day.get(a_year_earlier(day).date(), 0)))
    best = max(max(orders, previous) for _, orders, previous in rows)
    days: list[DayOrders] = [
        {
            "day": day,
            "orders": orders,
            "previous": previous,
            "change": percent_change(orders, previous),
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
    then = a_year_earlier(now)
    this_month = now.date().replace(day=1)
    first_month = _add_months(this_month, 1 - MONTH_CHART_MONTHS)
    start = now.replace(
        year=first_month.year, month=first_month.month, day=1, hour=0, minute=0, second=0, microsecond=0
    )
    per_month = dict(
        revenue_orders()
        .filter(Q(created__gte=a_year_earlier(start), created__lte=then) | Q(created__gte=start, created__lte=now))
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
        rows.append((month, per_month.get(month, ZERO), per_month.get(_add_months(month, -12), ZERO)))
    best = max(max(revenue, previous) for _, revenue, previous in rows)
    months: list[MonthRevenue] = [
        {
            "month": month,
            "revenue": revenue,
            "previous": previous,
            "change": percent_change(revenue, previous),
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


def get_salutation() -> str:
    """The greeting for the shop's local time of day: good morning from 5:00, good afternoon from 11:00, good
    evening from 18:00 (and through the night)."""
    hour = timezone.localtime().hour
    if 5 <= hour < 11:
        return pgettext("manage", "Good morning")
    if 11 <= hour < 18:
        return pgettext("manage", "Good afternoon")
    return pgettext("manage", "Good evening")


def get_todays_tasks(shop: Shop) -> list[Task]:
    """What the shop manager has to do, one task for each kind there is: open orders, reviews to moderate, due rating
    mails and products out of stock (only when a product manages its stock). The greeting tile links each kind to
    the list of its things by ``key``."""
    orders = sum(state["count"] for state in get_open_orders())
    reviews = get_reviews_to_moderate()
    mails = get_due_rating_mails(shop)
    out_of_stock = stock.get_products_out_of_stock() or 0
    lines = [
        ("orders", orders, npgettext("manage", "%(count)s order to process", "%(count)s orders to process", orders)),
        (
            "reviews",
            reviews,
            npgettext("manage", "%(count)s review to moderate", "%(count)s reviews to moderate", reviews),
        ),
        (
            "rating-mails",
            mails,
            npgettext("manage", "%(count)s rating mail is due", "%(count)s rating mails are due", mails),
        ),
        (
            "out-of-stock",
            out_of_stock,
            npgettext(
                "manage", "%(count)s product is out of stock", "%(count)s products are out of stock", out_of_stock
            ),
        ),
    ]
    return [{"key": key, "text": text % {"count": count}} for key, count, text in lines if count]
