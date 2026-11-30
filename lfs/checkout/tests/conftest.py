"""Shared data for the checkout tests: LFS's default shop with all countries, a product, and customers with a cart."""

import pytest
from django.contrib.auth.models import User
from django.core.cache import cache
from django.core.management import call_command

from lfs.addresses.models import Address
from lfs.cart.models import Cart, CartItem
from lfs.catalog.models import Product
from lfs.core.models import Country
from lfs.core.utils import get_default_shop
from lfs.customer.models import Customer
from lfs.payment.models import PaymentMethod
from lfs.payment.settings import BY_INVOICE
from lfs.shipping.models import ShippingMethod
from lfs.tax.models import Tax


@pytest.fixture(autouse=True)
def empty_cache():
    """Start every test with an empty cache: carts, customers and shops are cached by id, and SQLite hands out the
    same ids again after a test's rollback."""
    cache.clear()


@pytest.fixture
def shop(db):
    """LFS's default shop, selling to and shipping to every country."""
    call_command("loaddata", "lfs_shop.xml", verbosity=0)
    shop = get_default_shop()
    shop.invoice_countries.set(Country.objects.all())
    shop.shipping_countries.set(Country.objects.all())
    return shop


@pytest.fixture
def tax(db):
    return Tax.objects.create(rate=19)


@pytest.fixture
def product(shop, tax):
    """An active product that costs 100 (gross)."""
    return Product.objects.create(name="Spade", slug="spade", sku="sku-spade", price=100, tax=tax, active=True)


@pytest.fixture
def standard_shipping(shop, tax):
    return ShippingMethod.objects.create(name="Standard", active=True, price=1, tax=tax)


def address(country: str, **fields) -> Address:
    """Create an address in the country with the given ISO code."""
    values = {"firstname": "John", "lastname": "Doe", "line1": "Street 42", "city": "Berlin", "zip_code": "10115"}
    values.update(fields)
    return Address.objects.create(country=Country.objects.get(code=country), **values)


@pytest.fixture
def customer(shop, product, standard_shipping):
    """A registered customer "joe" with a German invoice and shipping address, standard shipping, payment by invoice,
    and the product once in the cart."""
    user = User.objects.create_user(username="joe", password="bloggs", email="joe@example.com")
    customer = Customer.objects.create(
        user=user,
        selected_shipping_method=standard_shipping,
        selected_payment_method=PaymentMethod.objects.get(pk=BY_INVOICE),
        selected_invoice_address=address("de", email="joe@example.com", phone="030 1234"),
        selected_shipping_address=address("de", firstname="Jane", line1="Garden Way 1"),
    )
    CartItem.objects.create(cart=Cart.objects.create(user=user), product=product, amount=1)
    return customer


@pytest.fixture
def customer_client(client, customer):
    """A test client logged in as the customer."""
    client.login(username="joe", password="bloggs")
    return client


@pytest.fixture
def visitor_client(client, product):
    """A test client of an anonymous visitor with the product in the cart."""
    cart = Cart.objects.create(session=client.session.session_key)
    CartItem.objects.create(cart=cart, product=product, amount=1)
    return client
