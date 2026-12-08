"""Saving criteria through every management page that edits them (the criteria tabs of discounts, customer taxes,
payment and shipping methods, and the criteria of payment and shipping prices): the order of the rows the form sends
in ``criterion`` is the order of the criteria, and a form whose order does not name each of its rows exactly once is
refused as a whole."""

from typing import Callable

import pytest
from django.urls import reverse

from lfs.criteria.models import CartPriceCriterion, Criterion, WeightCriterion, WidthCriterion
from lfs.customer_tax.models import CustomerTax
from lfs.discounts.models import Discount
from lfs.payment.models import PaymentMethod, PaymentMethodPrice
from lfs.shipping.models import ShippingMethod, ShippingMethodPrice

pytestmark = pytest.mark.django_db

CART_PRICE = "lfs.criteria.models.CartPriceCriterion"
WIDTH = "lfs.criteria.models.WidthCriterion"


def shipping_price() -> ShippingMethodPrice:
    return ShippingMethodPrice.objects.create(shipping_method=ShippingMethod.objects.create(name="Std"), price=4.9)


def payment_price() -> PaymentMethodPrice:
    return PaymentMethodPrice.objects.create(payment_method=PaymentMethod.objects.create(name="Invoice"), price=1.0)


# How to create an object with criteria, and the URL its criteria are saved to.
PAGES: list[tuple[Callable, str, str]] = [
    (lambda: Discount.objects.create(name="Summer", value=10.0), "lfs_manage_discount_criteria", "id"),
    (lambda: CustomerTax.objects.create(rate=19.0), "lfs_manage_customer_tax_criteria", "id"),
    (lambda: PaymentMethod.objects.create(name="Invoice"), "lfs_manage_payment_method_criteria", "id"),
    (lambda: ShippingMethod.objects.create(name="Standard"), "lfs_manage_shipping_method_criteria", "id"),
    (payment_price, "lfs_manage_save_payment_price_criteria", "price_id"),
    (shipping_price, "lfs_manage_save_shipping_price_criteria", "price_id"),
]
PAGE_IDS = ["discount", "tax", "payment", "shipping", "payment-price", "shipping-price"]


@pytest.fixture(params=PAGES, ids=PAGE_IDS)
def page(request):
    """An object with three stored criteria (cart price > 10, weight > 5, width < 30, in this order) and the URL its
    criteria are saved to."""
    create, url_name, kwarg = request.param
    obj = create()
    CartPriceCriterion.objects.create(content=obj, operator=Criterion.GREATER_THAN, value=10, position=10)
    WeightCriterion.objects.create(content=obj, operator=Criterion.GREATER_THAN, value=5, position=20)
    WidthCriterion.objects.create(content=obj, operator=Criterion.LESS_THAN, value=30, position=30)
    return obj, reverse(url_name, kwargs={kwarg: obj.id})


def row(row_id: str, type_: str, operator: int, value: str) -> dict[str, str]:
    """The fields the form sends for one criterion row."""
    return {f"type-{row_id}": type_, f"operator-{row_id}": str(operator), f"value-{row_id}": value}


def stored_rows(obj) -> dict[str, str]:
    """The fields the form sends for the stored criteria of ``obj``, unchanged."""
    data = {}
    for criterion in obj.get_criteria():
        path = f"{type(criterion).__module__}.{type(criterion).__name__}"
        data.update(row(f"ex{criterion.id}", path, criterion.operator, str(criterion.value)))
    return data


def ids(obj) -> list[str]:
    """The row ids of the stored criteria of ``obj`` in their order."""
    return [f"ex{criterion.id}" for criterion in obj.get_criteria()]


def stored(obj) -> list[tuple[type, float, int]]:
    """Type, value and position of the stored criteria of ``obj`` in their order."""
    obj = type(obj).objects.get(pk=obj.pk)
    return [(type(c), c.value, c.position) for c in obj.get_criteria()]


def test_saving_stores_the_criteria_in_the_order_of_the_rows(manager, page):
    obj, url = page
    cart, weight, width = ids(obj)

    response = manager.post(url, {**stored_rows(obj), "criterion": [width, cart, weight]}, HTTP_HX_REQUEST="true")

    assert response.status_code == 200
    assert stored(obj) == [(WidthCriterion, 30.0, 10), (CartPriceCriterion, 10.0, 20), (WeightCriterion, 5.0, 30)]


def test_adding_removing_and_reordering_are_stored_with_one_save(manager, page):
    obj, url = page
    cart, weight, width = ids(obj)
    data = stored_rows(obj)
    # The weight criterion is marked to be removed: its fields are not sent.
    for name in [f"type-{weight}", f"operator-{weight}", f"value-{weight}"]:
        del data[name]
    data.update(row("a1b2", CART_PRICE, Criterion.LESS_THAN, "500"))

    response = manager.post(url, {**data, "criterion": [width, "a1b2", cart]}, HTTP_HX_REQUEST="true")

    assert response.status_code == 200
    assert stored(obj) == [(WidthCriterion, 30.0, 10), (CartPriceCriterion, 500.0, 20), (CartPriceCriterion, 10.0, 30)]


@pytest.mark.parametrize(
    "order",
    [
        pytest.param(lambda cart, weight, width: [cart, weight], id="a row missing"),
        pytest.param(lambda cart, weight, width: [cart, weight, width, "ex999"], id="an unknown row"),
        pytest.param(lambda cart, weight, width: [cart, weight, width, width], id="a row twice"),
        pytest.param(lambda cart, weight, width: [], id="no order"),
    ],
)
def test_an_order_that_does_not_name_each_row_once_is_refused_and_nothing_is_stored(manager, page, order):
    obj, url = page
    before = stored(obj)
    data = stored_rows(obj)
    data.update(row(ids(obj)[0], WIDTH, Criterion.LESS_THAN, "1"))

    response = manager.post(url, {**data, "criterion": order(*ids(obj))}, HTTP_HX_REQUEST="true")

    assert response.status_code == 400
    assert stored(obj) == before
