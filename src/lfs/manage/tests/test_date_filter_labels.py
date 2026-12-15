"""The date filters of the order, cart and customer lists look alike but filter by different dates: each names the
date it filters by, as the list's date column does, and the customer filter says that it only finds registered
customers, because guests have no registration date."""

import re

import pytest
from django.contrib.auth.models import User
from django.urls import reverse

from lfs.addresses.models import Address
from lfs.cart.models import Cart
from lfs.customer.models import Customer
from lfs.order.models import Order

pytestmark = pytest.mark.django_db


@pytest.fixture
def shop_data(db) -> Customer:
    """An order, a cart and a registered customer, so that each list shows its filter."""
    address = Address.objects.create()
    Order.objects.create(invoice_address=address, shipping_address=address)
    Cart.objects.create(session="guest")
    return Customer.objects.create(user=User.objects.create_user("jane"))


def date_placeholders(html: str) -> list[str]:
    """Return the placeholders of the date inputs of the filter, in their order on the page."""
    inputs = re.findall(r'<input[^>]*name="(?:start|end)"[^>]*>', html)
    return [re.search(r'placeholder="([^"]*)"', i).group(1) for i in inputs]


@pytest.mark.parametrize(
    "url,placeholders",
    [
        (reverse("lfs_manage_orders"), ["Erstellt ab", "Erstellt bis"]),
        (reverse("lfs_manage_carts"), ["Geändert ab", "Geändert bis"]),
        (reverse("lfs_manage_customers"), ["Registriert ab", "Registriert bis"]),
    ],
)
def test_each_date_filter_names_the_date_it_filters_by(manager, settings, shop_data, url: str, placeholders):
    settings.LANGUAGE_CODE = "de"

    html = manager.get(url).content.decode()

    assert date_placeholders(html) == placeholders


def test_the_customer_filter_on_a_customers_page_names_the_registration_date(manager, settings, shop_data):
    settings.LANGUAGE_CODE = "de"

    html = manager.get(reverse("lfs_manage_customer", kwargs={"customer_id": shop_data.id})).content.decode()

    assert date_placeholders(html) == ["Registriert ab", "Registriert bis"]


@pytest.mark.parametrize("url_name", ["lfs_manage_customers", "lfs_manage_customer"])
def test_the_customer_date_filter_says_it_only_finds_registered_customers(manager, settings, shop_data, url_name):
    settings.LANGUAGE_CODE = "de"
    kwargs = {"customer_id": shop_data.id} if url_name == "lfs_manage_customer" else {}

    html = manager.get(reverse(url_name, kwargs=kwargs)).content.decode()

    form = html.split('name="start"')[1].split("</form>")[0]
    assert "nur registrierte Kunden" in re.sub(r"<[^>]+>|\s+", " ", form)
