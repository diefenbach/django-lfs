"""Filtering orders with lfs.order.filters.filter_orders, the filter of the management's order list: by state (or all
open states), payment method, days in the shop's time zone (Berlin, both days included) and customer name. A filter
that is not given leaves the orders open on that side."""

import datetime

import pytest
from django.utils import timezone

from lfs.addresses.models import Address
from lfs.order.filters import filter_orders
from lfs.order.models import Order
from lfs.order.settings import CLOSED, PAID, SUBMITTED
from lfs.payment.models import PaymentMethod

pytestmark = pytest.mark.django_db


def local(*args: int) -> datetime.datetime:
    """A moment in the shop's time zone (Berlin)."""
    return timezone.make_aware(datetime.datetime(*args))


def order(
    state: int = PAID,
    created: datetime.datetime | None = None,
    payment_method: PaymentMethod | None = None,
    firstname: str = "Jane",
    lastname: str = "Doe",
) -> Order:
    """An order with the given state, creation time, payment method and customer name."""
    address = Address.objects.create(firstname=firstname, lastname=lastname, line1="Garden Way 1")
    o = Order.objects.create(
        invoice_address=address,
        shipping_address=address,
        state=state,
        payment_method=payment_method,
        customer_firstname=firstname,
        customer_lastname=lastname,
    )
    if created:
        Order.objects.filter(pk=o.pk).update(created=created)
    return o


def pks(orders) -> set[int]:
    return set(orders.values_list("pk", flat=True))


def test_without_filters_all_orders_are_kept():
    orders = {order(PAID).pk, order(CLOSED).pk}

    assert pks(filter_orders(Order.objects.all())) == orders


def test_filters_by_one_state():
    paid = order(PAID)
    order(CLOSED)

    assert pks(filter_orders(Order.objects.all(), state=PAID)) == {paid.pk}


def test_open_filters_by_all_open_order_states():
    submitted, paid = order(SUBMITTED), order(PAID)
    order(CLOSED)

    assert pks(filter_orders(Order.objects.all(), state="open")) == {submitted.pk, paid.pk}


def test_filters_by_payment_method():
    invoice = PaymentMethod.objects.create(name="Invoice")
    prepayment = PaymentMethod.objects.create(name="Prepayment")
    by_invoice = order(payment_method=invoice)
    order(payment_method=prepayment)

    assert pks(filter_orders(Order.objects.all(), payment_method_id=invoice.pk)) == {by_invoice.pk}


def test_filters_by_days_in_the_shops_time_zone_both_days_included():
    first = order(created=local(2026, 11, 1, 0, 10))  # still 31 October in UTC
    last = order(created=local(2026, 11, 30, 23, 50))
    order(created=local(2026, 10, 31, 23, 50))
    order(created=local(2026, 12, 1, 0, 10))

    result = filter_orders(Order.objects.all(), start=datetime.date(2026, 11, 1), end=datetime.date(2026, 11, 30))

    assert pks(result) == {first.pk, last.pk}


def test_only_a_start_day_leaves_the_end_open():
    before = order(created=local(2026, 10, 31, 23, 50))
    later = order(created=local(2027, 1, 1, 9, 0))

    assert pks(filter_orders(Order.objects.all(), start=datetime.date(2026, 11, 1))) == {later.pk}
    assert pks(filter_orders(Order.objects.all(), end=datetime.date(2026, 10, 31))) == {before.pk}


def test_filters_by_first_or_last_name_ignoring_case():
    jane = order(firstname="Jane", lastname="Doe")
    john = order(firstname="John", lastname="Janeway")
    order(firstname="Max", lastname="Mustermann")

    assert pks(filter_orders(Order.objects.all(), name="jane")) == {jane.pk, john.pk}
