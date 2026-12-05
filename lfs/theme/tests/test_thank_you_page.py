"""The thank-you page after an order: the order's key data once, and the ways on."""

import pytest
from django.contrib.auth.models import User
from django.core.management import call_command
from django.urls import reverse
from django.utils import translation

from lfs.addresses.models import Address
from lfs.order.models import Order
from lfs.payment.models import PaymentMethod
from lfs.shipping.models import ShippingMethod


@pytest.fixture
def order(db):
    call_command("loaddata", "lfs_shop.xml", verbosity=0)
    address = Address.objects.create()
    return Order.objects.create(
        number="1042",
        invoice_address=address,
        shipping_address=address,
        price=249.9,
        payment_method=PaymentMethod.objects.create(name="PayPal"),
        shipping_method=ShippingMethod.objects.create(name="Lieferung"),
    )


def thank_you_page(client, order=None) -> str:
    """The page as the checkout shows it: it finds the order in the session once."""
    if order is not None:
        session = client.session
        session["order"] = order.pk
        session.save()
    with translation.override("de"):
        return client.get(reverse("lfs_thank_you")).content.decode()


def test_shows_the_key_data_of_the_order(client, order):
    html = thank_you_page(client, order)

    assert "1042" in html
    assert "PayPal" in html
    assert "Lieferung" in html
    assert "249,90" in html


def test_a_reload_shows_only_the_thanks(client, order):
    thank_you_page(client, order)

    html = thank_you_page(client)

    assert "Vielen Dank für Ihre Bestellung!" in html
    assert "1042" not in html


def test_guests_are_sent_on_shopping_but_not_to_orders_they_cannot_see(client, order):
    html = thank_you_page(client, order)

    assert f'href="{reverse("lfs_shop_view")}"' in html
    assert f'href="{reverse("lfs_my_orders")}"' not in html


def test_customers_with_an_account_find_their_orders(client, order):
    client.force_login(User.objects.create_user("erika", password="secret"))

    html = thank_you_page(client, order)

    assert f'href="{reverse("lfs_my_orders")}"' in html
