"""The stock figures of the shop (lfs.catalog.stock) with their thresholds as arguments: how many products with low
stock are listed, and how many days without a sale make a shelf warmer. Creation times are set relative to the
current moment, so the tests pass at any time of day."""

import datetime

import pytest
from django.utils import timezone

from lfs.addresses.models import Address
from lfs.catalog.models import Product
from lfs.catalog.stock import get_low_stock, get_shelf_warmers
from lfs.order.models import Order, OrderItem
from lfs.order.settings import PAID

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("shop")]


def stocked(name: str, amount: float, days_ago: int = 200) -> Product:
    """An active product that manages its stock, with ``amount`` in stock, created ``days_ago`` days ago."""
    product = Product.objects.create(
        name=name, slug=name.lower(), active=True, manage_stock_amount=True, stock_amount=amount
    )
    Product.objects.filter(pk=product.pk).update(creation_date=timezone.now() - datetime.timedelta(days=days_ago))
    return product


def sold(product: Product, days_ago: int) -> None:
    """A paid order of ``product`` created ``days_ago`` days ago."""
    address = Address.objects.create(firstname="Jane", lastname="Doe", line1="Garden Way 1")
    o = Order.objects.create(invoice_address=address, shipping_address=address, state=PAID)
    Order.objects.filter(pk=o.pk).update(created=timezone.now() - datetime.timedelta(days=days_ago))
    OrderItem.objects.create(order=o, product=product, product_name=product.name, product_amount=1)


def test_low_stock_lists_no_more_products_than_the_limit():
    one, two = stocked("One", 1), stocked("Two", 2)
    stocked("Three", 3)

    low = get_low_stock(5, limit=2)

    assert [p["product_id"] for p in low] == [one.pk, two.pk]


def test_shelf_warmers_are_the_products_not_sold_for_the_given_days():
    lamp = stocked("Lamp", 5)
    sold(lamp, days_ago=40)  # a shelf warmer after 30 days, not after 90
    chair = stocked("Chair", 3)
    sold(chair, days_ago=10)
    stocked("New", 9, days_ago=20)  # not 30 days old yet

    assert [p["product_id"] for p in get_shelf_warmers(days=30)] == [lamp.pk]
    assert get_shelf_warmers() == []


def test_shelf_warmers_list_no_more_products_than_the_limit_and_all_without_one():
    for n in range(7):
        stocked(f"Product {n}", 10 - n)

    assert [p["stock"] for p in get_shelf_warmers(limit=2)] == [10, 9]
    assert len(get_shelf_warmers()) == 5
    assert len(get_shelf_warmers(limit=None)) == 7
