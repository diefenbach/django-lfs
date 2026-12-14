"""The dashboard of the management, tested through a real request as a shop manager: what is to do (open orders by
state, reviews to moderate, products out of stock, due rating mails), how the shop is going (revenue today, this
month and this year compared with the previous year, average order value, revenue per day), the latest orders and
the top products. The clock is fixed at 14:00 on 6 December 2026 in Berlin. Which day "this month" starts on around
midnight is tested in lfs/manage/tests/test_local_day.py."""

import datetime
import re

from decimal import Decimal

import pytest
from django.contrib.auth.models import User
from django.urls import reverse
from django.utils import timezone
from django.utils.formats import date_format
from reviews.models import Review

from lfs.addresses.models import Address
from lfs.catalog.models import Product
from lfs.catalog.settings import PRODUCT_WITH_VARIANTS, VARIANT
from lfs.customer.models import Customer
from lfs.manage.dashboard.tiles import TILES, switch_tiles
from lfs.manage.orders.forms import OPEN
from lfs.marketing.models import OrderRatingMail
from lfs.order.models import Order, OrderItem
from lfs.order.settings import (
    CANCELED,
    CLOSED,
    PAID,
    PAYMENT_FAILED,
    PAYMENT_FLAGGED,
    PREPARED,
    SENT,
    SUBMITTED,
)

pytestmark = pytest.mark.django_db

# 14:00 on 6 December 2026 in Berlin.
NOW = datetime.datetime(2026, 12, 6, 13, 0, tzinfo=datetime.timezone.utc)


@pytest.fixture(autouse=True)
def fixed_clock(monkeypatch):
    monkeypatch.setattr(timezone, "now", lambda: NOW)


def local(*args: int) -> datetime.datetime:
    """A moment in the shop's time zone (Berlin)."""
    return timezone.make_aware(datetime.datetime(*args))


def get(manager):
    return manager.get(reverse("lfs_manage_dashboard"))


def tile(response, key: str):
    """The data of the shown tile ``key``."""
    for item in response.context["tiles"]:
        if item["tile"].key == key:
            return item["data"]
    raise AssertionError(f"tile {key} is not shown")


def order(
    state: int = PAID,
    price: float = 0.0,
    created: datetime.datetime | None = None,
    closed_days_ago: int = 0,
    items=(),
) -> Order:
    address = Address.objects.create(firstname="Jane", lastname="Doe", email="jane@example.com", line1="Garden Way 1")
    o = Order.objects.create(
        invoice_address=address,
        shipping_address=address,
        state=state,
        price=price,
        customer_firstname="Jane",
        customer_lastname="Doe",
        customer_email="jane@example.com",
    )
    Order.objects.filter(pk=o.pk).update(
        created=created or NOW, state_modified=NOW - datetime.timedelta(days=closed_days_ago)
    )
    for product, amount in items:
        OrderItem.objects.create(order=o, product=product, product_name=product.name, product_amount=amount)
    o.refresh_from_db()
    return o


def product(name: str, **kwargs) -> Product:
    return Product.objects.create(name=name, slug=name.lower(), **kwargs)


# To do


def test_counts_the_open_orders_by_state(manager):
    for state in (SUBMITTED, SUBMITTED, PAID, PREPARED, PAYMENT_FAILED, PAYMENT_FLAGGED, SENT, CLOSED, CANCELED):
        order(state)

    open_orders = tile(get(manager), "open-orders")["open_orders"]

    assert [(o["state"], o["count"]) for o in open_orders] == [
        (SUBMITTED, 2),
        (PAID, 1),
        (PREPARED, 1),
        (PAYMENT_FAILED, 1),
        (PAYMENT_FLAGGED, 1),
    ]


def test_does_not_count_a_hidden_state_as_open(manager, prepared_hidden):
    for state in (SUBMITTED, PREPARED):
        order(state)

    open_orders = tile(get(manager), "open-orders")["open_orders"]

    assert [(o["state"], o["count"]) for o in open_orders] == [
        (SUBMITTED, 1),
        (PAID, 0),
        (PAYMENT_FAILED, 0),
        (PAYMENT_FLAGGED, 0),
    ]


def test_each_open_order_state_leads_to_the_order_list_filtered_by_it(manager):
    order(PAYMENT_FLAGGED)
    content = get(manager).content.decode()

    form = content.split(f'value="{PAYMENT_FLAGGED}"')[0].rsplit("<form", 1)[1]
    assert f'action="{reverse("lfs_manage_set_order_filter")}"' in form
    assert 'name="state"' in form


def test_counts_the_reviews_waiting_for_moderation_and_leads_to_the_inactive_reviews(manager):
    lamp = product("Lamp")
    Review.objects.create(content=lamp, user_name="A", score=5, active=False)
    Review.objects.create(content=lamp, user_name="B", score=4, active=False)
    Review.objects.create(content=lamp, user_name="C", score=3, active=True)

    response = get(manager)

    assert tile(response, "reviews-to-moderate")["count"] == 2
    content = response.content.decode()
    form = content.split('name="active" value="0"')[0].rsplit("<form", 1)[1]
    assert f'action="{reverse("lfs_apply_review_filters_list")}"' in form


def test_counts_the_products_out_of_stock_among_those_that_manage_their_stock(manager):
    product("Empty", manage_stock_amount=True, stock_amount=0)
    product("Oversold", manage_stock_amount=True, stock_amount=-2)
    product("Stocked", manage_stock_amount=True, stock_amount=5)
    product("Unmanaged", manage_stock_amount=False, stock_amount=0)
    # Counted once, as the product list shows it once, however many of its variants are out of stock.
    shirt = product("Shirt", sub_type=PRODUCT_WITH_VARIANTS)
    for size, amount in [("s", 0), ("m", 0), ("l", 3)]:
        product(f"Shirt-{size}", sub_type=VARIANT, parent=shirt, manage_stock_amount=True, stock_amount=amount)

    response = get(manager)

    assert tile(response, "out-of-stock")["count"] == 3
    content = response.content.decode()
    form = content.split('name="stock" value="out"')[0].rsplit("<form", 1)[1]
    assert f'action="{reverse("lfs_apply_product_filters_list")}"' in form


def test_the_stock_tile_says_so_when_no_product_manages_its_stock(manager):
    product("Unmanaged", manage_stock_amount=False, stock_amount=0)

    response = get(manager)

    content = response.content.decode()
    section = content.split('id="out-of-stock"')[1].split("</section>")[0]
    assert "No product manages its stock amount." in section
    assert 'name="stock" value="out"' not in section  # no button to an empty list


def test_counts_the_orders_due_for_a_rating_mail(manager):
    due = order(CLOSED, closed_days_ago=20)
    order(CLOSED, closed_days_ago=20)
    OrderRatingMail.objects.create(order=due)
    # Mails sent for orders that are no longer due must not be subtracted.
    OrderRatingMail.objects.create(order=order(CLOSED, closed_days_ago=3))
    OrderRatingMail.objects.create(order=order(SUBMITTED))

    response = get(manager)

    assert tile(response, "due-rating-mails")["count"] == 1
    assert f'href="{reverse("lfs_manage_rating_mails")}"' in response.content.decode()


def mailed_at(sent: datetime.datetime) -> None:
    mail = OrderRatingMail.objects.create(order=order(CLOSED, closed_days_ago=20))
    OrderRatingMail.objects.filter(pk=mail.pk).update(send_date=sent)


def test_the_rating_mails_tile_shows_the_mails_sent_today_in_the_shops_time_zone_and_the_last_sending(manager):
    mailed_at(local(2026, 12, 5, 23, 50))  # yesterday
    mailed_at(local(2026, 12, 6, 0, 30))  # today in Berlin, still yesterday in UTC
    mailed_at(local(2026, 12, 6, 10, 0))

    response = get(manager)

    assert tile(response, "due-rating-mails")["sent"] == {"today": 2, "last": local(2026, 12, 6, 10, 0)}
    section = response.content.decode().split('<section id="due-rating-mails"')[1].split("</section>")[0]
    assert f'href="{reverse("lfs_manage_rating_mails")}?tab=sent">sent today: 2</a>' in section
    assert f"last sent: {date_format(local(2026, 12, 6, 10, 0), 'SHORT_DATETIME_FORMAT')}" in section


def test_the_rating_mails_tile_says_nothing_of_sent_mails_before_the_first_one(manager):
    section = get(manager).content.decode().split('<section id="due-rating-mails"')[1].split("</section>")[0]

    assert "sent today" not in section and "last sent" not in section


def customer(username: str | None, joined: datetime.datetime | None = None) -> Customer:
    """A customer; with a username a registered one, who joined at ``joined``."""
    if username is None:
        return Customer.objects.create(session="anonymous")
    user = User.objects.create_user(username)
    User.objects.filter(pk=user.pk).update(date_joined=joined or NOW)
    return Customer.objects.create(user=user)


def test_counts_the_customers_registered_in_the_last_30_days(manager, admin_user):
    show_all_tiles(admin_user)
    customer("today", local(2026, 12, 6, 9, 0))
    customer("first-day", local(2026, 11, 7, 0, 10))  # the first of the 30 days, just after midnight
    customer("too-old", local(2026, 11, 6, 23, 50))
    customer(None)  # an anonymous customer, who never registered

    response = get(manager)

    assert tile(response, "new-customers")["count"] == 2
    html = response.content.decode().split('id="new-customers"')[1].split("</section>")[0]
    assert ">2<" in html
    assert f'href="{reverse("lfs_manage_customers")}"' in html


# How it is going


def test_revenue_counts_neither_canceled_nor_failed_nor_flagged_orders(manager):
    order(PAID, 100, local(2026, 12, 6, 9, 0))
    order(SUBMITTED, 50, local(2026, 12, 6, 10, 0))
    order(SENT, 20, local(2026, 12, 6, 11, 0))
    order(CANCELED, 1000, local(2026, 12, 6, 9, 0))
    order(PAYMENT_FAILED, 500, local(2026, 12, 6, 9, 0))
    order(PAYMENT_FLAGGED, 300, local(2026, 12, 6, 9, 0))

    response = get(manager)

    assert [tile(response, f"revenue-{period}")["period"]["revenue"] for period in ("today", "month", "year")] == [
        170,
        170,
        170,
    ]
    assert tile(response, "average-order-value")["average"]["value"] == Decimal("56.67")  # 170 / 3


def test_average_order_value_of_this_year_against_the_same_period_of_the_previous_year(manager):
    order(PAID, 100, local(2026, 3, 1, 9, 0))
    order(PAID, 200, local(2026, 12, 6, 9, 0))
    order(PAID, 50, local(2025, 6, 1, 9, 0))
    order(PAID, 250, local(2025, 12, 6, 9, 0))
    order(PAID, 9000, local(2025, 12, 6, 15, 0))  # after this moment one year earlier
    order(CANCELED, 9000, local(2025, 6, 1, 9, 0))

    response = get(manager)

    assert tile(response, "average-order-value")["average"] == {"value": 150, "previous": 150, "change": 0}
    html = response.content.decode().split('id="average-order-value"')[1].split("</section>")[0]
    assert "150.00 EUR" in html
    assert "Previous year" in html


def test_average_order_value_has_no_change_without_orders_in_the_previous_year(manager):
    order(PAID, 100, local(2026, 3, 1, 9, 0))

    assert tile(get(manager), "average-order-value")["average"] == {"value": 100, "previous": None, "change": None}


def test_revenue_of_today_month_and_year_against_the_same_period_of_the_previous_year(manager):
    order(PAID, 100, local(2026, 12, 6, 9, 0))  # today
    order(PAID, 50, local(2026, 12, 2, 9, 0))  # this month
    order(PAID, 250, local(2026, 2, 1, 9, 0))  # this year
    order(PAID, 80, local(2025, 12, 6, 9, 0))  # same day last year, before 14:00
    order(PAID, 999, local(2025, 12, 6, 15, 0))  # same day last year, but after 14:00: not yet comparable
    order(PAID, 120, local(2025, 12, 1, 9, 0))  # same month last year
    order(PAID, 400, local(2025, 6, 1, 9, 0))  # same year last year
    order(CANCELED, 5000, local(2025, 12, 6, 9, 0))

    response = get(manager)

    assert tile(response, "revenue-today")["period"] == {"revenue": 100, "previous": 80, "change": 25}
    assert tile(response, "revenue-month")["period"] == {"revenue": 150, "previous": 200, "change": -25}
    assert tile(response, "revenue-year")["period"] == {"revenue": 400, "previous": 600, "change": -33}


def test_shows_no_change_when_the_previous_year_had_no_revenue(manager):
    order(PAID, 100, local(2026, 12, 6, 9, 0))

    response = get(manager)

    assert tile(response, "revenue-today")["period"] == {"revenue": 100, "previous": 0, "change": None}
    assert "%" not in response.content.decode().split('id="revenue-today"')[1].split("</section>")[0]


def test_shows_the_change_against_the_previous_year_as_percentage(manager):
    order(PAID, 100, local(2026, 12, 6, 9, 0))
    order(PAID, 80, local(2025, 12, 6, 9, 0))

    html = get(manager).content.decode().split('id="revenue-today"')[1].split("</section>")[0]

    assert "+25" in html
    assert "100,00 EUR" in html or "100.00 EUR" in html


def test_revenue_per_day_of_the_last_30_days(manager):
    order(PAID, 100, local(2026, 12, 6, 9, 0))
    order(PAID, 30, local(2026, 12, 5, 0, 10))  # just after midnight: counts for the shop's day, the 5th
    order(PAID, 20, local(2026, 12, 4, 23, 50))
    order(CANCELED, 1000, local(2026, 12, 5, 9, 0))
    order(PAID, 70, local(2026, 11, 7, 9, 0))  # first day of the 30
    order(PAID, 900, local(2026, 11, 6, 9, 0))  # 31 days ago

    response = get(manager)

    days = tile(response, "revenue-per-day")["chart"]["days"]
    assert len(days) == 30
    assert (days[0]["day"], days[-1]["day"]) == (datetime.date(2026, 11, 7), datetime.date(2026, 12, 6))
    revenue = {d["day"]: d["revenue"] for d in days if d["revenue"]}
    assert revenue == {
        datetime.date(2026, 11, 7): 70,
        datetime.date(2026, 12, 4): 20,
        datetime.date(2026, 12, 5): 30,
        datetime.date(2026, 12, 6): 100,
    }
    chart = response.content.decode().split("<svg")[1].split("</svg>")[0]
    assert 'role="img"' in chart
    # A column per day: the best day (the 6th, 100) reaches the top, a day without revenue has no height.
    assert (days[-1]["y"], days[-1]["height"]) == (6, 48)
    assert days[1]["height"] == 0
    assert days[0]["height"] == round(48 * 70 / 100)
    assert (chart.count('<rect class="this-year"'), chart.count('<rect class="previous-year"')) == (30, 30)
    assert chart.count("<title>") == 30


def test_revenue_per_day_against_the_same_day_of_the_previous_year(manager):
    order(PAID, 100, local(2026, 12, 6, 9, 0))
    order(PAID, 70, local(2025, 11, 7, 9, 0))  # a year before the first of the 30 days
    order(PAID, 30, local(2025, 12, 5, 0, 10))  # just after midnight: counts for the shop's day, the 5th
    order(PAID, 20, local(2025, 12, 4, 23, 50))
    order(PAID, 80, local(2025, 12, 6, 9, 0))  # a year before today, before this moment
    order(PAID, 999, local(2025, 12, 6, 15, 0))  # a year before today, after this moment: not yet comparable
    order(PAID, 900, local(2025, 11, 6, 9, 0))  # a year before the 31st day back
    order(CANCELED, 1000, local(2025, 12, 5, 9, 0))
    order(PAYMENT_FAILED, 500, local(2025, 12, 5, 9, 0))
    order(PAYMENT_FLAGGED, 300, local(2025, 12, 5, 9, 0))

    days = tile(get(manager), "revenue-per-day")["chart"]["days"]

    previous = {d["day"]: d["previous"] for d in days if d["previous"]}
    assert previous == {
        datetime.date(2026, 11, 7): 70,
        datetime.date(2026, 12, 4): 20,
        datetime.date(2026, 12, 5): 30,
        datetime.date(2026, 12, 6): 80,
    }
    assert days[1]["previous"] == 0
    assert days[-1]["revenue"] == 100


def test_the_values_of_the_daily_chart_show_the_change_against_the_previous_year(manager):
    order(PAID, 150, local(2026, 12, 6, 9, 0))
    order(PAID, 100, local(2025, 12, 6, 9, 0))
    order(PAID, 30, local(2026, 12, 5, 9, 0))
    order(PAID, 60, local(2025, 12, 5, 9, 0))
    order(PAID, 10, local(2026, 12, 4, 9, 0))  # no revenue a year earlier

    response = get(manager)

    days = tile(response, "revenue-per-day")["chart"]["days"]
    assert [d["change"] for d in days[-3:]] == [None, -50, 50]
    values = response.content.decode().split('id="revenue-chart"')[1].split("</details>")[0].split("<details")[1]
    rows = [
        re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", row)).strip() for row in re.findall(r"<tr>(.*?)</tr>", values, re.S)
    ]
    assert rows[-1].endswith("+50 %") and rows[-2].endswith("-50 %") and rows[-3].endswith("–")


def test_revenue_per_day_is_scaled_to_the_best_day_of_both_years(manager):
    order(PAID, 100, local(2026, 12, 6, 9, 0))
    order(PAID, 200, local(2025, 12, 1, 9, 0))

    response = get(manager)

    revenue = tile(response, "revenue-per-day")["chart"]
    days = revenue["days"]
    assert (revenue["chart_max"], revenue["chart_half"]) == (200, 100)
    # The best day of the previous year reaches the top, this year's best day only half of it.
    assert days[-1]["height"] == 24
    assert (days[-6]["previous_y"], days[-6]["previous_height"]) == (6, 48)
    assert days[0]["previous_height"] == 0
    chart = response.content.decode().split('id="revenue-chart"')[1].split("<details")[0]
    assert "200.00 EUR" in chart
    # Each day has two columns, as the months: the previous year's on the left, this year's on the right.
    assert '<rect class="previous-year" x="482" y="6" width="8" height="48"' in chart
    assert '<rect class="this-year" x="590" y="30" width="8" height="24"' in chart
    assert "<polyline" not in chart
    assert "Sun, 12/06/2026: 100.00 EUR (Previous year: 0.00 EUR)" in chart
    assert "Last 30 days" in chart and "Previous year" in chart
    values = response.content.decode().split('id="revenue-chart"')[1].split("</details>")[0].split("<details")[1]
    assert '<th class="text-end">Previous year</th>' in values
    assert '<td class="text-end">100.00 EUR</td><td class="text-end">0.00 EUR</td>' in values


def test_orders_per_day_of_the_last_30_days_against_the_previous_year(manager, admin_user):
    show_all_tiles(admin_user)
    for minute in range(4):
        order(PAID, 10, local(2026, 12, 6, 9, minute))  # today, the best day
    order(SENT, 10, local(2026, 12, 6, 15, 0))  # today, after this moment (the fixed clock)
    order(CANCELED, 10, local(2026, 12, 6, 9, 30))  # canceled: no order that counts
    order(PAID, 10, local(2025, 12, 6, 9, 0))  # the same date a year earlier, before this moment
    order(PAID, 10, local(2025, 12, 6, 16, 0))  # the same date a year earlier, after this moment
    order(PAID, 10, local(2026, 11, 7, 0, 10))  # the first of the 30 days
    order(PAID, 10, local(2025, 11, 7, 0, 10))
    order(PAID, 10, local(2025, 11, 7, 0, 20))
    order(PAID, 10, local(2026, 11, 6, 23, 50))  # before the 30 days

    response = get(manager)

    chart = tile(response, "orders-per-day")["chart"]
    days = chart["days"]
    assert (days[0]["day"], days[-1]["day"]) == (datetime.date(2026, 11, 7), datetime.date(2026, 12, 6))
    assert [(d["orders"], d["previous"]) for d in (days[0], days[1], days[-1])] == [(1, 2), (0, 0), (4, 1)]
    assert chart["chart_max"] == 4
    # Scaled to the best day of both years (today, 4 orders) reaching the top.
    assert (days[-1]["height"], days[0]["previous_height"]) == (48, 24)
    html = response.content.decode().split('id="orders-per-day"')[1].split("</section>")[0]
    svg = html.split("<svg")[1].split("</svg>")[0]
    assert (svg.count('class="this-year"'), svg.count('class="previous-year"')) == (30, 30)
    # The values show the change against the previous year, none without orders a year earlier.
    assert [d["change"] for d in (days[0], days[1], days[-1])] == [-50, None, 300]
    rows = [
        re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", row)).strip()
        for row in re.findall(r"<tr>(.*?)</tr>", html.split("<details")[1], re.S)
    ]
    assert rows[1].endswith("1 2 -50 %") and rows[2].endswith("0 0 –") and rows[-1].endswith("4 1 +300 %")


def test_revenue_per_month_of_the_last_12_months_against_the_previous_year(manager):
    order(PAID, 100, local(2026, 1, 15, 9, 0))
    order(PAID, 40, local(2025, 1, 20, 9, 0))  # January of the previous year
    order(PAID, 50, local(2026, 12, 1, 9, 0))  # this month so far
    order(PAID, 30, local(2025, 12, 3, 9, 0))  # this month a year earlier, before this moment
    order(PAID, 999, local(2025, 12, 20, 9, 0))  # this month a year earlier, after this moment
    order(PAID, 500, local(2024, 12, 20, 9, 0))  # before the 12 months of the previous year
    order(CANCELED, 700, local(2026, 6, 1, 9, 0))

    response = get(manager)

    months = tile(response, "revenue-per-month")["chart"]["months"]
    assert len(months) == 12
    assert (months[0]["month"], months[-1]["month"]) == (datetime.date(2026, 1, 1), datetime.date(2026, 12, 1))
    assert (months[0]["revenue"], months[0]["previous"]) == (100, 40)
    assert (months[-1]["revenue"], months[-1]["previous"]) == (50, 30)
    assert (months[5]["revenue"], months[5]["previous"]) == (0, 0)
    chart = response.content.decode().split('id="monthly-revenue-chart"')[1].split("<details")[0]
    # A pair of columns per month, the previous year next to this year, scaled to the best month of both (January,
    # 100) reaching the top; a month without revenue has no height.
    assert (chart.count('class="this-year"'), chart.count('class="previous-year"')) == (12, 12)
    assert months[0]["height"] == 48 and months[0]["previous_height"] == round(48 * 40 / 100)
    assert months[5]["height"] == 0
    assert ">Jan<" in chart and ">Dec<" in chart
    assert "100.00 EUR" in chart


def test_the_values_of_the_monthly_chart_show_the_change_against_the_previous_year(manager):
    order(PAID, 100, local(2026, 1, 15, 9, 0))
    order(PAID, 40, local(2025, 1, 20, 9, 0))
    order(PAID, 20, local(2026, 12, 1, 9, 0))
    order(PAID, 30, local(2025, 12, 3, 9, 0))
    order(PAID, 10, local(2026, 6, 1, 9, 0))  # no revenue a year earlier

    table = get(manager).content.decode().split('id="monthly-revenue-chart"')[1].split("</table>")[0]
    rows = {
        month: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", row)).strip()
        for row in re.findall(r"<tr>(.*?)</tr>", table, re.S)
        if (month := re.search(r"<td>(\w+) 2026</td>", row)) and (month := month.group(1))
    }
    assert rows["January"].endswith("+150 %")
    assert rows["December"].endswith("-33 %")
    assert rows["June"].endswith("–")  # no percentage without revenue a year earlier
    assert rows["May"].endswith("–")


# Lists


def test_lists_the_last_10_orders_without_customer_data(manager):
    orders = [order(PAID, 10 + i, local(2026, 12, 1 + i % 5, 9, i)) for i in range(12)]
    Order.objects.filter(pk=orders[-1].pk).update(number="LFS-4711")

    response = get(manager)

    latest = tile(response, "latest-orders")["orders"]
    expected = sorted(orders, key=lambda o: o.created, reverse=True)[:10]
    assert [o.pk for o in latest] == [o.pk for o in expected]
    content = response.content.decode()
    assert "LFS-4711" in content
    assert f'href="{reverse("lfs_manage_order", kwargs={"order_id": expected[0].pk})}"' in content
    for personal in ("Jane", "Doe", "jane@example.com", "Garden Way"):
        assert personal not in content


def created(product: Product, days_ago: int) -> Product:
    Product.objects.filter(pk=product.pk).update(creation_date=NOW - datetime.timedelta(days=days_ago))
    return product


def test_lists_the_shelf_warmers_with_the_most_stock_not_sold_in_90_days(manager, admin_user):
    show_all_tiles(admin_user)

    def stocked(name: str, amount: float, days_ago: int = 200, **kwargs) -> Product:
        fields = {"active": True, "manage_stock_amount": True, "stock_amount": amount, **kwargs}
        return created(product(name, **fields), days_ago)

    lamp, chair, desk = stocked("Lamp", 3), stocked("Chair", 7), stocked("Desk", 3)
    sofa, bed, rug, vase = stocked("Sofa", 1), stocked("Bed", 2), stocked("Rug", 4), stocked("Vase", 9)
    order(SENT, created=local(2026, 6, 1, 9, 0), items=[(desk, 1)])  # sold before the 90 days
    order(PAID, created=local(2026, 11, 1, 9, 0), items=[(vase, 1)])  # sold within the 90 days
    order(CANCELED, created=local(2026, 11, 1, 9, 0), items=[(rug, 1)])  # a canceled order sells nothing
    deleted = order(PAID, created=local(2026, 11, 2, 9, 0), items=[(product("Gone"), 1)])
    Product.objects.filter(name="Gone").delete()  # its order item stays, without a product
    assert deleted.items.filter(product=None).exists()
    stocked("New", 50, days_ago=30)  # too new to be a shelf warmer
    stocked("Empty", 0)
    stocked("Unmanaged", 20, manage_stock_amount=False)
    stocked("Inactive", 20, active=False)
    shirt = stocked("Shirt", 0, sub_type=PRODUCT_WITH_VARIANTS)
    small = stocked("Shirt S", 5, sub_type=VARIANT, parent=shirt)

    response = get(manager)

    warmers = tile(response, "shelf-warmers")["products"]
    assert [(p["product_id"], p["stock"]) for p in warmers] == [
        (chair.pk, 7),
        (small.pk, 5),
        (rug.pk, 4),
        (desk.pk, 3),
        (lamp.pk, 3),
    ]
    assert warmers[3]["last_sold"] == local(2026, 6, 1, 9, 0) and warmers[0]["last_sold"] is None
    html = response.content.decode().split('id="shelf-warmers"')[1].split("</section>")[0]
    assert f'href="{reverse("lfs_manage_product_data", kwargs={"id": chair.pk})}"' in html
    assert "Never" in html
    assert sofa.name not in html and bed.name not in html  # less stock than the first five


def test_the_shelf_warmers_say_when_there_are_none(manager, admin_user):
    show_all_tiles(admin_user)

    response = get(manager)

    assert tile(response, "shelf-warmers")["products"] == []
    assert "No products in stock that have not sold for 90 days." in response.content.decode()


def review(product: Product, score: float, active: bool, created: datetime.datetime) -> Review:
    r = Review.objects.create(
        content=product,
        user_name="Jane Doe",
        user_email="jane@example.com",
        comment="Lovely",
        score=score,
        active=active,
    )
    Review.objects.filter(pk=r.pk).update(creation_date=created)
    return r


def test_lists_the_5_newest_reviews_without_customer_data(manager, admin_user):
    show_all_tiles(admin_user)
    lamp, chair = product("Lamp"), product("Chair")
    oldest = review(lamp, 1, True, local(2026, 11, 1, 9, 0))
    reviews = [review(chair if i % 2 else lamp, 1 + i, i % 2 == 0, local(2026, 12, 1 + i, 9, 0)) for i in range(5)]

    response = get(manager)

    latest = tile(response, "latest-reviews")["reviews"]
    assert [r["review_id"] for r in latest] == [r.pk for r in reversed(reviews)]
    assert oldest.pk not in [r["review_id"] for r in latest]
    assert [(r["product"], r["score"], r["active"]) for r in latest[:2]] == [("Lamp", 5, True), ("Chair", 4, False)]
    html = response.content.decode().split('id="latest-reviews"')[1].split("</section>")[0]
    assert f'href="{reverse("lfs_manage_review", kwargs={"id": reviews[-1].pk})}"' in html
    assert "To moderate" in html
    for personal in ("Jane", "jane@example.com", "Lovely"):
        assert personal not in html


def test_the_newest_reviews_say_when_there_are_none(manager, admin_user):
    show_all_tiles(admin_user)

    response = get(manager)

    assert tile(response, "latest-reviews")["reviews"] == []
    assert "No reviews yet." in response.content.decode()


def show_all_tiles(user: User) -> None:
    """Switches on every tile, also those that are off by default, such as the top products and the new customers."""
    switch_tiles(user, [t.key for t in TILES])


def test_top_products_is_not_shown_until_the_manager_switches_it_on(manager):
    assert "top-products" not in [item["tile"].key for item in get(manager).context["tiles"]]


def test_lists_the_top_5_products_of_the_last_30_days_by_quantity(manager, admin_user):
    show_all_tiles(admin_user)
    lamp, chair, desk, sofa, bed, rug, vase = (
        product(n) for n in ("Lamp", "Chair", "Desk", "Sofa", "Bed", "Rug", "Vase")
    )
    order(PAID, created=local(2026, 12, 1, 9, 0), items=[(lamp, 2), (chair, 1), (desk, 4)])
    order(SENT, created=local(2026, 11, 20, 9, 0), items=[(chair, 3), (sofa, 1), (bed, 1)])
    order(CANCELED, created=local(2026, 12, 1, 9, 0), items=[(rug, 100)])
    order(PAID, created=local(2026, 11, 1, 9, 0), items=[(vase, 100)])  # older than 30 days

    response = get(manager)

    top = tile(response, "top-products")["products"]
    assert [(p["name"], p["quantity"]) for p in top] == [
        ("Chair", 4),
        ("Desk", 4),
        ("Lamp", 2),
        ("Bed", 1),
        ("Sofa", 1),
    ]
    assert f'href="{reverse("lfs_manage_product_data", kwargs={"id": chair.pk})}"' in response.content.decode()


def test_an_empty_shop_shows_empty_states(manager, admin_user):
    show_all_tiles(admin_user)
    response = get(manager)

    assert tile(response, "open-orders")["open_orders"] == [
        {"state": state, "name": name, "count": 0}
        for state, name in [
            (SUBMITTED, "Submitted"),
            (PAID, "Paid"),
            (PREPARED, "Prepared"),
            (PAYMENT_FAILED, "Payment Failed"),
            (PAYMENT_FLAGGED, "Payment Flagged"),
        ]
    ]
    assert [tile(response, key)["count"] for key in ("reviews-to-moderate", "out-of-stock", "due-rating-mails")] == [
        0,
        None,
        0,
    ]
    assert tile(response, "revenue-year")["period"] == {"revenue": 0, "previous": 0, "change": None}
    assert tile(response, "average-order-value")["average"] == {"value": None, "previous": None, "change": None}
    assert (list(tile(response, "latest-orders")["orders"]), tile(response, "top-products")["products"]) == ([], [])
    content = response.content.decode()
    assert "No orders yet." in content
    assert "No products sold in the last 30 days." in content


def test_needs_few_queries_however_many_orders_there_are(manager, admin_user, django_assert_max_num_queries):
    show_all_tiles(admin_user)  # the most a dashboard can compute
    lamp = product("Lamp", manage_stock_amount=True, stock_amount=0)
    for i in range(20):
        order(PAID, 10, local(2026, 12, 1, 9, i), items=[(lamp, 1)])
        review(lamp, 5, True, local(2026, 12, 1, 9, i))

    # One query per figure tile (computed only when shown; two for the reviews and their products, two for the low
    # stock and its threshold, two for the back-in-stock notifications and the products waited for, two for the due
    # and the sent rating mails), plus the user's dashboard settings, session and shop.
    with django_assert_max_num_queries(32):  # the greeting counts the tasks again and reads the shop and its country
        get(manager)


def test_large_counts_are_shown_with_thousands_separators(manager):
    Product.objects.bulk_create(
        Product(name=f"P{i}", slug=f"p-{i}", manage_stock_amount=True, stock_amount=0, effective_price=0)
        for i in range(1234)
    )

    content = get(manager).content.decode()

    assert ">1,234<" in content


def test_revenue_chart_labels_its_values_and_days(manager):
    order(PAID, 100.02, local(2026, 12, 6, 9, 0))
    order(PAID, 40, local(2026, 11, 20, 9, 0))

    content = get(manager).content.decode()

    chart = content.split('id="revenue-chart"')[1].split("</details>")[0].split("<details")[0]
    # The value axis: the best day at the top, half of it, and zero.
    assert "100.02 EUR" in chart
    assert "50.01 EUR" in chart  # with its cents, not rounded to whole euros
    assert "0.00 EUR" in chart
    # The day axis: every fifth day counted back from today.
    for label in ("06.12.", "01.12.", "26.11.", "21.11.", "16.11.", "11.11."):
        assert f">{label}<" in chart
    assert ">07.12.<" not in chart and ">02.12.<" not in chart


def quick_links(response) -> list[tuple[str, str]]:
    """The links of the tile "Quick links" in the page: their targets and names."""
    content = response.content.decode()
    section = re.search(r'<section id="quick-links".*?</section>', content, re.S)
    if section is None:
        return []
    return [
        (href, re.sub(r"<[^>]+>", "", name).strip())
        for href, name in re.findall(r'<a [^>]*href="([^"]+)"[^>]*>(.*?)</a>', section.group(0), re.S)
    ]


def test_quick_links_lead_to_the_orders_the_products_and_the_categories(manager):
    response = get(manager)

    assert quick_links(response) == [
        (reverse("lfs_manage_orders"), "Orders"),
        (reverse("lfs_manage_products"), "Products"),
        (reverse("lfs_manage_categories"), "Categories"),
    ]


def test_quick_links_are_gone_when_the_manager_switches_them_off(manager, admin_user):
    assert quick_links(get(manager))  # shown by default

    switch_tiles(admin_user, [t.key for t in TILES if t.default and t.key != "quick-links"])

    response = get(manager)
    assert quick_links(response) == []
    assert tile(response, "latest-orders") is not None  # the other tiles stay


def footer(html: str, key: str) -> str | None:
    """Return the footer of the tile with the given key, None if it has none."""
    section = html.split(f'<section id="{key}"')[1].split("</section>")[0]
    return section.split('class="card-footer')[1] if 'class="card-footer' in section else None


ORDERS = reverse("lfs_manage_orders")
# What each tile's footer leads to: a link (href) or a form (action, with the filter it sets).
FOOTERS = {
    "latest-orders": f'href="{ORDERS}"',
    "open-orders": f'action="{reverse("lfs_manage_set_order_filter")}"',
    "reviews-to-moderate": f'action="{reverse("lfs_apply_review_filters_list")}"',
    "out-of-stock": f'action="{reverse("lfs_apply_product_filters_list")}"',
    "due-rating-mails": f'href="{reverse("lfs_manage_rating_mails")}"',
    "revenue-today": f'href="{ORDERS}"',
    "revenue-month": f'href="{ORDERS}"',
    "revenue-year": f'href="{ORDERS}"',
    "average-order-value": f'href="{ORDERS}"',
    "revenue-per-day": f'href="{ORDERS}"',
    "revenue-per-month": f'href="{ORDERS}"',
    "orders-per-day": f'href="{ORDERS}"',
    "new-customers": f'href="{reverse("lfs_manage_customers")}"',
    "latest-reviews": f'href="{reverse("lfs_manage_reviews")}"',
    "back-in-stock": f'href="{reverse("lfs_manage_back_in_stock")}"',
}


def test_every_tile_with_a_list_leads_to_it_from_its_footer(manager, admin_user):
    show_all_tiles(admin_user)
    product("Lamp", manage_stock_amount=True, stock_amount=0)  # the stock tile has a footer only then

    html = get(manager).content.decode()

    for key, target in FOOTERS.items():
        assert target in (footer(html, key) or ""), key
    for key in ("greeting", "quick-links", "top-products", "shelf-warmers"):
        assert footer(html, key) is None, key


def test_the_open_orders_footer_shows_all_open_orders(manager):
    html = get(manager).content.decode()

    assert f'name="state" value="{OPEN}"' in footer(html, "open-orders")
