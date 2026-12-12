"""The revenue and order figures of the shop (lfs.order.figures) for an explicit period: whole days in the shop's time
zone (Berlin), both included, compared with the same days a year earlier. Every order has a fixed creation time, so
the tests do not depend on the clock."""

import datetime

import pytest
from django.utils import timezone

from lfs.addresses.models import Address
from lfs.catalog.models import Product
from lfs.order.figures import get_average_order_value, get_period_revenue, get_top_products
from lfs.order.models import Order, OrderItem
from lfs.order.settings import CANCELED, PAID, SENT

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("shop")]


def local(*args: int) -> datetime.datetime:
    """A moment in the shop's time zone (Berlin)."""
    return timezone.make_aware(datetime.datetime(*args))


def order(price: float, created: datetime.datetime, state: int = PAID, items=()) -> Order:
    """An order of ``price`` created at ``created`` with the given (product, amount) items."""
    address = Address.objects.create(firstname="Jane", lastname="Doe", line1="Garden Way 1")
    o = Order.objects.create(invoice_address=address, shipping_address=address, state=state, price=price)
    Order.objects.filter(pk=o.pk).update(created=created)
    for product, amount in items:
        OrderItem.objects.create(order=o, product=product, product_name=product.name, product_amount=amount)
    return o


def test_revenue_of_a_period_counts_its_first_and_last_day_completely_in_the_shops_time_zone():
    order(100, local(2026, 11, 1, 0, 10))  # just after midnight in Berlin, still 31 October in UTC
    order(20, local(2026, 11, 30, 23, 50))
    order(999, local(2026, 10, 31, 23, 50))  # the day before
    order(999, local(2026, 12, 1, 0, 10))  # the day after
    order(5000, local(2026, 11, 15, 12, 0), state=CANCELED)
    order(80, local(2025, 11, 30, 23, 50))  # the last day of the period a year earlier
    order(999, local(2025, 12, 1, 0, 10))

    revenue = get_period_revenue(datetime.date(2026, 11, 1), datetime.date(2026, 11, 30))

    assert revenue == {"revenue": 120, "previous": 80, "change": 50}


def test_until_ends_the_period_and_the_previous_year_at_the_same_moment():
    order(100, local(2026, 12, 6, 9, 0))
    order(999, local(2026, 12, 6, 15, 0))
    order(80, local(2025, 12, 6, 9, 0))
    order(999, local(2025, 12, 6, 15, 0))  # after the same moment a year earlier

    revenue = get_period_revenue(
        datetime.date(2026, 12, 1), datetime.date(2026, 12, 6), until=local(2026, 12, 6, 14, 0)
    )

    assert revenue == {"revenue": 100, "previous": 80, "change": 25}


def test_average_order_value_of_a_period_against_the_same_days_a_year_earlier():
    order(100, local(2026, 3, 1, 0, 10))
    order(200, local(2026, 3, 31, 23, 50))
    order(999, local(2026, 4, 1, 0, 10))
    order(9000, local(2026, 3, 15, 12, 0), state=CANCELED)
    order(150, local(2025, 3, 31, 23, 50))

    value = get_average_order_value(datetime.date(2026, 3, 1), datetime.date(2026, 3, 31))

    assert value == {"value": 150, "previous": 150, "change": 0}


def test_average_order_value_is_none_for_a_period_without_orders():
    order(100, local(2026, 3, 1, 9, 0))

    value = get_average_order_value(datetime.date(2026, 4, 1), datetime.date(2026, 4, 30))

    assert value == {"value": None, "previous": None, "change": None}


def test_top_products_of_a_period_up_to_the_limit():
    lamp, chair, desk, vase = (
        Product.objects.create(name=n, slug=n.lower()) for n in ("Lamp", "Chair", "Desk", "Vase")
    )
    order(0, local(2026, 11, 1, 0, 10), items=[(lamp, 2), (chair, 1)])
    order(0, local(2026, 11, 30, 23, 50), state=SENT, items=[(desk, 3), (chair, 3)])
    order(0, local(2026, 12, 1, 0, 10), items=[(vase, 100)])  # after the period
    order(0, local(2026, 11, 15, 12, 0), state=CANCELED, items=[(vase, 100)])

    top = get_top_products(datetime.date(2026, 11, 1), datetime.date(2026, 11, 30), limit=2)

    assert [(p["product_id"], p["quantity"]) for p in top] == [(chair.pk, 4), (desk.pk, 3)]
