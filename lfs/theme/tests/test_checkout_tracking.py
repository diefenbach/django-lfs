"""GA4 checkout tracking on check-and-pay: with lfs_gtm installed, shipping and payment are pushed once."""

import importlib.util

import pytest
from django.conf import settings
from django.contrib.sites.models import Site
from django.core.management import call_command
from django.test import override_settings
from django.urls import reverse
from lfs.catalog.models import Product
from lfs.checkout.settings import CHECKOUT_TYPE_ANON
from lfs.core.models import Shop
from lfs.customer.models import Customer
from lfs.payment.models import PaymentMethod
from lfs.shipping.models import ShippingMethod

pytestmark = pytest.mark.skipif(not importlib.util.find_spec("lfs_gtm"), reason="needs the lfs_gtm add-on")


@pytest.fixture
def checkout_client(client, db):
    """A visitor with a deck board in the cart and an address who chose shipping and payment and sent that step."""
    call_command("loaddata", "lfs_shop.xml", verbosity=0)
    Site.objects.update_or_create(id=settings.SITE_ID, defaults={"domain": "shop.example", "name": "shop"})
    Shop.objects.update(checkout_type=CHECKOUT_TYPE_ANON)
    shipping = ShippingMethod.objects.create(name="Spedition", active=True, priority=1)
    payment, _ = PaymentMethod.objects.get_or_create(name="Vorkasse", defaults={"active": True, "priority": 1})
    board = Product.objects.create(name="Terrassendiele", slug="terrassendiele", price=10, active=True)
    client.post(reverse("lfs_add_to_cart"), {"action": "add-to-cart", "product_id": board.id, "quantity": 2})
    # Check and pay sends a visitor without a complete address back to the addresses step.
    address = {"firstname": "Bob", "lastname": "Builder", "line1": "Main Street 1", "city": "Hamburg", "code": "20095"}
    address.update({"country": "DE", "email": "bob@example.com", "phone": "040 1234"})
    client.post(reverse("lfs_checkout_addresses"), {f"invoice-{key}": value for key, value in address.items()})
    Customer.objects.update(selected_shipping_method=shipping, selected_payment_method=payment)
    client.post(reverse("lfs_checkout_payment_and_shipping"))
    return client


def test_check_and_pay_pushes_shipping_and_payment_info_once(checkout_client):
    with override_settings(INSTALLED_APPS=[*settings.INSTALLED_APPS, "lfs_gtm"], GTM_ID="GTM-TEST"):
        first = checkout_client.get(reverse("lfs_checkout_check_and_pay")).content.decode()
        second = checkout_client.get(reverse("lfs_checkout_check_and_pay")).content.decode()

    assert 'id="add-shipping-info-event"' in first and '"shipping_tier": "Spedition"' in first
    assert 'id="add-payment-info-event"' in first and '"payment_type": "Vorkasse"' in first
    assert "add-payment-info-event" not in second
