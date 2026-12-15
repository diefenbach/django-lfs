"""The criteria of a payment or shipping price are edited in a dialog on the Prices tab; saving them there changes only
the criteria shown at the price. Opening their URL without htmx (a bookmark, a reload, a browser without scripts) and
saving without htmx lead back to that tab."""

import pytest
from django.urls import reverse

from lfs.criteria.models import Criterion
from lfs.payment.models import PaymentMethod, PaymentMethodPrice
from lfs.shipping.models import ShippingMethod, ShippingMethodPrice

pytestmark = pytest.mark.django_db

CART_PRICE = "lfs.criteria.models.CartPriceCriterion"


def payment_price() -> tuple[PaymentMethodPrice, str]:
    price = PaymentMethodPrice.objects.create(payment_method=PaymentMethod.objects.create(name="Invoice"), price=1)
    return price, reverse("lfs_manage_payment_method_prices", kwargs={"id": price.payment_method.id})


def shipping_price() -> tuple[ShippingMethodPrice, str]:
    price = ShippingMethodPrice.objects.create(shipping_method=ShippingMethod.objects.create(name="Std"), price=2)
    return price, reverse("lfs_manage_shipping_method_prices", kwargs={"id": price.shipping_method.id})


PRICES = [
    pytest.param(
        payment_price, "lfs_manage_payment_price_criteria", "lfs_manage_save_payment_price_criteria", id="payment"
    ),
    pytest.param(
        shipping_price, "lfs_manage_shipping_price_criteria", "lfs_manage_save_shipping_price_criteria", id="shipping"
    ),
]


@pytest.mark.parametrize("create, url_name, save_url_name", PRICES)
def test_opening_the_criteria_without_htmx_leads_to_the_prices_tab(manager, create, url_name, save_url_name):
    price, prices_tab = create()

    response = manager.get(reverse(url_name, kwargs={"price_id": price.id}))

    assert (response.status_code, response["Location"]) == (302, prices_tab)


@pytest.mark.parametrize("create, url_name, save_url_name", PRICES)
def test_saving_the_criteria_without_htmx_leads_to_the_prices_tab(manager, create, url_name, save_url_name):
    price, prices_tab = create()

    response = manager.post(reverse(save_url_name, kwargs={"price_id": price.id}), {})

    assert (response.status_code, response["Location"]) == (302, prices_tab)


@pytest.mark.parametrize("create, url_name, save_url_name", PRICES)
def test_saving_the_criteria_with_htmx_updates_only_the_criteria_of_the_price_on_the_tab(
    manager, create, url_name, save_url_name
):
    """Catches an answer that loads the Prices tab again (HX-Redirect), which drops the changes to the prices the
    manager has not saved yet: the answer replaces only the criteria shown at the price, found by the id its row on
    the tab has, and brings the message."""
    price, prices_tab = create()
    data = {"type-1": CART_PRICE, "operator-1": str(Criterion.GREATER_THAN), "criterion": "1", "value-1": "100"}

    response = manager.post(reverse(save_url_name, kwargs={"price_id": price.id}), data, HTTP_HX_REQUEST="true")

    assert "HX-Redirect" not in response
    [criterion] = price.get_criteria()
    assert criterion.value == 100
    cell_id = f'id="price-criteria-{price.id}"'
    assert cell_id in manager.get(prices_tab).content.decode()
    answer = response.content.decode()
    cell = answer.split(cell_id, 1)[1]
    assert 'hx-swap-oob="true"' in cell.split(">", 1)[0]
    assert str(criterion) in cell
    assert "Criteria have been saved." in answer
