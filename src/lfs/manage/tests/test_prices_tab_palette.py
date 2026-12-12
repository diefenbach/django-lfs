"""The Prices tab of a payment or shipping method adds prices with a button in the management's own colours (pine,
btn-primary), like "Add criterion", not in Bootstrap's stock green."""

import pytest
from django.urls import reverse

from lfs.payment.models import PaymentMethod
from lfs.shipping.models import ShippingMethod

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize(
    "create, url_name",
    [
        (lambda: PaymentMethod.objects.create(name="Invoice"), "lfs_manage_payment_method_prices"),
        (lambda: ShippingMethod.objects.create(name="Standard"), "lfs_manage_shipping_method_prices"),
    ],
    ids=["payment", "shipping"],
)
def test_the_prices_tab_uses_no_stock_bootstrap_green(manager, create, url_name):
    html = manager.get(reverse(url_name, kwargs={"id": create().id})).content.decode()

    assert "Add Price" in html
    assert "btn-success" not in html
