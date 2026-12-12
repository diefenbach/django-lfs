"""The criteria of a payment or shipping price are edited in a dialog on the Prices tab; opening their URL without
htmx (a bookmark, a reload, a browser without scripts) and saving without htmx lead back to that tab."""

import pytest
from django.urls import reverse

from lfs.payment.models import PaymentMethod, PaymentMethodPrice
from lfs.shipping.models import ShippingMethod, ShippingMethodPrice

pytestmark = pytest.mark.django_db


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
