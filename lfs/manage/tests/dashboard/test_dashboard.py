"""The dashboard of the management, tested through a real request as a shop manager: what is to do (open orders by
state, reviews to moderate, products out of stock, due rating mails), how the shop is going (revenue today, this
month and this year compared with the previous year, average order value, revenue per day), the latest orders and
the top products. The clock is fixed at 14:00 on 6 December 2026 in Berlin. Which day "this month" starts on around
midnight is tested in lfs/manage/tests/test_local_day.py."""

import datetime

import pytest
from django.urls import reverse
from django.utils import timezone
from reviews.models import Review

from lfs.addresses.models import Address
from lfs.catalog.models import Product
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

    open_orders = get(manager).context["todos"]["open_orders"]

    assert [(o["state"], o["count"]) for o in open_orders] == [
        (SUBMITTED, 2),
        (PAID, 1),
        (PREPARED, 1),
        (PAYMENT_FAILED, 1),
        (PAYMENT_FLAGGED, 1),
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

    assert response.context["todos"]["reviews_to_moderate"] == 2
    content = response.content.decode()
    form = content.split('name="active" value="0"')[0].rsplit("<form", 1)[1]
    assert f'action="{reverse("lfs_apply_review_filters_list")}"' in form


def test_counts_the_products_out_of_stock_among_those_that_manage_their_stock(manager):
    product("Empty", manage_stock_amount=True, stock_amount=0)
    product("Oversold", manage_stock_amount=True, stock_amount=-2)
    product("Stocked", manage_stock_amount=True, stock_amount=5)
    product("Unmanaged", manage_stock_amount=False, stock_amount=0)

    response = get(manager)

    assert response.context["todos"]["products_out_of_stock"] == 2
    assert f'href="{reverse("lfs_manage_products_list")}"' in response.content.decode()


def test_hides_the_stock_tile_when_no_product_manages_its_stock(manager):
    product("Unmanaged", manage_stock_amount=False, stock_amount=0)

    response = get(manager)

    assert response.context["todos"]["products_out_of_stock"] is None
    assert "Out of stock" not in response.content.decode()


def test_counts_the_orders_due_for_a_rating_mail(manager):
    due = order(CLOSED, closed_days_ago=20)
    order(CLOSED, closed_days_ago=20)
    OrderRatingMail.objects.create(order=due)
    # Mails sent for orders that are no longer due must not be subtracted.
    OrderRatingMail.objects.create(order=order(CLOSED, closed_days_ago=3))
    OrderRatingMail.objects.create(order=order(SUBMITTED))

    response = get(manager)

    assert response.context["todos"]["due_rating_mails"] == 1
    assert f'href="{reverse("lfs_manage_rating_mails")}"' in response.content.decode()


# How it is going


def test_revenue_counts_neither_canceled_nor_failed_nor_flagged_orders(manager):
    order(PAID, 100, local(2026, 12, 6, 9, 0))
    order(SUBMITTED, 50, local(2026, 12, 6, 10, 0))
    order(SENT, 20, local(2026, 12, 6, 11, 0))
    order(CANCELED, 1000, local(2026, 12, 6, 9, 0))
    order(PAYMENT_FAILED, 500, local(2026, 12, 6, 9, 0))
    order(PAYMENT_FLAGGED, 300, local(2026, 12, 6, 9, 0))

    revenue = get(manager).context["revenue"]

    assert (revenue["today"]["revenue"], revenue["month"]["revenue"], revenue["year"]["revenue"]) == (170, 170, 170)
    assert revenue["average_order_value"]["value"] == pytest.approx(170 / 3)


def test_average_order_value_of_this_year_against_the_same_period_of_the_previous_year(manager):
    order(PAID, 100, local(2026, 3, 1, 9, 0))
    order(PAID, 200, local(2026, 12, 6, 9, 0))
    order(PAID, 50, local(2025, 6, 1, 9, 0))
    order(PAID, 250, local(2025, 12, 6, 9, 0))
    order(PAID, 9000, local(2025, 12, 6, 15, 0))  # after this moment one year earlier
    order(CANCELED, 9000, local(2025, 6, 1, 9, 0))

    response = get(manager)

    assert response.context["revenue"]["average_order_value"] == {"value": 150, "previous": 150, "change": 0}
    tile = response.content.decode().split('id="average-order-value"')[1].split("</section>")[0]
    assert "150.00 EUR" in tile
    assert "Previous year" in tile


def test_average_order_value_has_no_change_without_orders_in_the_previous_year(manager):
    order(PAID, 100, local(2026, 3, 1, 9, 0))

    assert get(manager).context["revenue"]["average_order_value"] == {"value": 100, "previous": None, "change": None}


def test_revenue_of_today_month_and_year_against_the_same_period_of_the_previous_year(manager):
    order(PAID, 100, local(2026, 12, 6, 9, 0))  # today
    order(PAID, 50, local(2026, 12, 2, 9, 0))  # this month
    order(PAID, 250, local(2026, 2, 1, 9, 0))  # this year
    order(PAID, 80, local(2025, 12, 6, 9, 0))  # same day last year, before 14:00
    order(PAID, 999, local(2025, 12, 6, 15, 0))  # same day last year, but after 14:00: not yet comparable
    order(PAID, 120, local(2025, 12, 1, 9, 0))  # same month last year
    order(PAID, 400, local(2025, 6, 1, 9, 0))  # same year last year
    order(CANCELED, 5000, local(2025, 12, 6, 9, 0))

    revenue = get(manager).context["revenue"]

    assert revenue["today"] == {"revenue": 100, "previous": 80, "change": 25}
    assert revenue["month"] == {"revenue": 150, "previous": 200, "change": -25}
    assert revenue["year"] == {"revenue": 400, "previous": 600, "change": -33}


def test_shows_no_change_when_the_previous_year_had_no_revenue(manager):
    order(PAID, 100, local(2026, 12, 6, 9, 0))

    response = get(manager)

    assert response.context["revenue"]["today"] == {"revenue": 100, "previous": 0, "change": None}
    assert "%" not in response.content.decode().split('id="revenue-today"')[1].split("</section>")[0]


def test_shows_the_change_against_the_previous_year_as_percentage(manager):
    order(PAID, 100, local(2026, 12, 6, 9, 0))
    order(PAID, 80, local(2025, 12, 6, 9, 0))

    tile = get(manager).content.decode().split('id="revenue-today"')[1].split("</section>")[0]

    assert "+25" in tile
    assert "100,00 EUR" in tile or "100.00 EUR" in tile


def test_revenue_per_day_of_the_last_30_days(manager):
    order(PAID, 100, local(2026, 12, 6, 9, 0))
    order(PAID, 30, local(2026, 12, 5, 0, 10))  # just after midnight: counts for the shop's day, the 5th
    order(PAID, 20, local(2026, 12, 4, 23, 50))
    order(CANCELED, 1000, local(2026, 12, 5, 9, 0))
    order(PAID, 70, local(2026, 11, 7, 9, 0))  # first day of the 30
    order(PAID, 900, local(2026, 11, 6, 9, 0))  # 31 days ago

    response = get(manager)

    days = response.context["revenue"]["days"]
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
    assert chart.count("<rect") == 30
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

    days = get(manager).context["revenue"]["days"]

    previous = {d["day"]: d["previous"] for d in days if d["previous"]}
    assert previous == {
        datetime.date(2026, 11, 7): 70,
        datetime.date(2026, 12, 4): 20,
        datetime.date(2026, 12, 5): 30,
        datetime.date(2026, 12, 6): 80,
    }
    assert days[1]["previous"] == 0
    assert days[-1]["revenue"] == 100


def test_revenue_per_day_is_scaled_to_the_best_day_of_both_years(manager):
    order(PAID, 100, local(2026, 12, 6, 9, 0))
    order(PAID, 200, local(2025, 12, 1, 9, 0))

    response = get(manager)

    revenue = response.context["revenue"]
    days = revenue["days"]
    assert (revenue["chart_max"], revenue["chart_half"]) == (200, 100)
    # The best day of the previous year reaches the top, this year's best day only half of it.
    assert days[-1]["height"] == 24
    assert days[-6]["previous_y"] == 6
    assert days[0]["previous_y"] == 54
    chart = response.content.decode().split('id="revenue-chart"')[1].split("<details")[0]
    assert "200.00 EUR" in chart
    # The previous year is a line over the columns, through the middle of each day's column.
    polyline = chart.split("<polyline")[1].split("/>")[0]
    assert "10,54 " in polyline and "490,6 " in polyline and "590,54" in polyline
    assert "Sun, 12/06/2026: 100.00 EUR (Previous year: 0.00 EUR)" in chart
    assert "Last 30 days" in chart and "Previous year" in chart
    values = response.content.decode().split('id="revenue-chart"')[1].split("</details>")[0].split("<details")[1]
    assert '<th class="text-end">Previous year</th>' in values
    assert '<td class="text-end">100.00 EUR</td><td class="text-end">0.00 EUR</td>' in values


def test_revenue_per_month_of_the_last_12_months_against_the_previous_year(manager):
    order(PAID, 100, local(2026, 1, 15, 9, 0))
    order(PAID, 40, local(2025, 1, 20, 9, 0))  # January of the previous year
    order(PAID, 50, local(2026, 12, 1, 9, 0))  # this month so far
    order(PAID, 30, local(2025, 12, 3, 9, 0))  # this month a year earlier, before this moment
    order(PAID, 999, local(2025, 12, 20, 9, 0))  # this month a year earlier, after this moment
    order(PAID, 500, local(2024, 12, 20, 9, 0))  # before the 12 months of the previous year
    order(CANCELED, 700, local(2026, 6, 1, 9, 0))

    response = get(manager)

    months = response.context["monthly_revenue"]["months"]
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


# Lists


def test_lists_the_last_10_orders_without_customer_data(manager):
    orders = [order(PAID, 10 + i, local(2026, 12, 1 + i % 5, 9, i)) for i in range(12)]
    Order.objects.filter(pk=orders[-1].pk).update(number="LFS-4711")

    response = get(manager)

    latest = response.context["latest_orders"]
    expected = sorted(orders, key=lambda o: o.created, reverse=True)[:10]
    assert [o.pk for o in latest] == [o.pk for o in expected]
    content = response.content.decode()
    assert "LFS-4711" in content
    assert f'href="{reverse("lfs_manage_order", kwargs={"order_id": expected[0].pk})}"' in content
    for personal in ("Jane", "Doe", "jane@example.com", "Garden Way"):
        assert personal not in content


def test_lists_the_top_5_products_of_the_last_30_days_by_quantity(manager):
    lamp, chair, desk, sofa, bed, rug, vase = (
        product(n) for n in ("Lamp", "Chair", "Desk", "Sofa", "Bed", "Rug", "Vase")
    )
    order(PAID, created=local(2026, 12, 1, 9, 0), items=[(lamp, 2), (chair, 1), (desk, 4)])
    order(SENT, created=local(2026, 11, 20, 9, 0), items=[(chair, 3), (sofa, 1), (bed, 1)])
    order(CANCELED, created=local(2026, 12, 1, 9, 0), items=[(rug, 100)])
    order(PAID, created=local(2026, 11, 1, 9, 0), items=[(vase, 100)])  # older than 30 days

    response = get(manager)

    top = response.context["top_products"]
    assert [(p["name"], p["quantity"]) for p in top] == [
        ("Chair", 4),
        ("Desk", 4),
        ("Lamp", 2),
        ("Bed", 1),
        ("Sofa", 1),
    ]
    assert f'href="{reverse("lfs_manage_product_data", kwargs={"id": chair.pk})}"' in response.content.decode()


def test_an_empty_shop_shows_empty_states(manager):
    response = get(manager)

    context = response.context
    assert context["todos"] == {
        "open_orders": [
            {"state": state, "name": name, "count": 0}
            for state, name in [
                (SUBMITTED, "Submitted"),
                (PAID, "Paid"),
                (PREPARED, "Prepared"),
                (PAYMENT_FAILED, "Payment Failed"),
                (PAYMENT_FLAGGED, "Payment Flagged"),
            ]
        ],
        "reviews_to_moderate": 0,
        "products_out_of_stock": None,
        "due_rating_mails": 0,
    }
    assert context["revenue"]["year"] == {"revenue": 0, "previous": 0, "change": None}
    assert context["revenue"]["average_order_value"] == {"value": None, "previous": None, "change": None}
    assert (list(context["latest_orders"]), context["top_products"]) == ([], [])
    content = response.content.decode()
    assert "No orders yet." in content
    assert "No products sold in the last 30 days." in content


def test_needs_few_queries_however_many_orders_there_are(manager, django_assert_max_num_queries):
    lamp = product("Lamp", manage_stock_amount=True, stock_amount=0)
    for i in range(20):
        order(PAID, 10, local(2026, 12, 1, 9, i), items=[(lamp, 1)])

    with django_assert_max_num_queries(13):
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
