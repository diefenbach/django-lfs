"""Shared data for the attack tests: LFS's default shop selling to all countries, a product, a registered customer
with addresses and a cart, an anonymous visitor with a cart, and helpers to send the shop's forms."""

import pytest
from django.contrib.auth.models import User
from django.test import Client

from lfs.addresses.models import Address
from lfs.cart.models import Cart, CartItem
from lfs.catalog.models import Product
from lfs.core.models import Country, Shop
from lfs.customer.models import Customer
from lfs.payment.models import PaymentMethod
from lfs.payment.settings import BY_INVOICE
from lfs.shipping.models import ShippingMethod
from lfs.tax.models import Tax


@pytest.fixture
def shop(shop: Shop) -> Shop:
    """LFS's default shop, selling to and shipping to every country, without the PayPal add-on's payment method
    (the add-on is not installed in the tests)."""
    shop.invoice_countries.set(Country.objects.all())
    shop.shipping_countries.set(Country.objects.all())
    PaymentMethod.objects.filter(name="PayPal").update(active=False)
    return shop


@pytest.fixture
def tax(db) -> Tax:
    return Tax.objects.create(rate=19)


@pytest.fixture
def product(shop: Shop, tax: Tax) -> Product:
    """An active product sold in whole units that costs 100 (gross)."""
    return Product.objects.create(name="Spade", slug="spade", sku="sku-spade", price=100, tax=tax, active=True)


@pytest.fixture
def standard_shipping(shop: Shop, tax: Tax) -> ShippingMethod:
    """The only shipping method: costs 1, valid everywhere."""
    return ShippingMethod.objects.create(name="Standard", active=True, price=1, tax=tax, priority=10)


def address(country: str, **fields: str) -> Address:
    """Create a complete address in the country with the given ISO code."""
    values = {"firstname": "John", "lastname": "Doe", "line1": "Street 42", "city": "Berlin", "zip_code": "10115"}
    values.update(fields)
    return Address.objects.create(country=Country.objects.get(code=country), **values)


@pytest.fixture
def customer(shop: Shop, product: Product, standard_shipping: ShippingMethod) -> Customer:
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
def customer_client(client: Client, customer: Customer) -> Client:
    """A test client logged in as the customer."""
    client.login(username="joe", password="bloggs")
    return client


@pytest.fixture
def victim_item(shop: Shop, product: Product) -> CartItem:
    """An item in the cart of another visitor's session: the target of attacks on someone else's cart."""
    cart = Cart.objects.create(session="the-victims-session-key")
    return CartItem.objects.create(cart=cart, product=product, amount=3)
