"""Shared data for the attack tests: a victim customer with an order, a cart, and addresses, and an attacker who knows
the ids of these objects and tries to reach them."""

from dataclasses import dataclass

import pytest
from django.contrib.auth.models import User
from django.test import Client

from lfs.addresses.models import Address
from lfs.cart.models import Cart, CartItem
from lfs.catalog.models import Product
from lfs.core.models import Country, Shop
from lfs.customer.models import Customer
from lfs.order.models import Order, OrderItem
from lfs.tax.models import Tax

VICTIM_SECRET = "Victim-Secret-Street 7"


@dataclass
class Victim:
    """The customer whose data the attacker is after."""

    user: User
    customer: Customer
    invoice_address: Address
    shipping_address: Address
    order: Order
    cart: Cart
    cart_item: CartItem


@pytest.fixture
def shop(shop) -> Shop:
    """LFS's default shop, selling to and shipping to every country."""
    shop.invoice_countries.set(Country.objects.all())
    shop.shipping_countries.set(Country.objects.all())
    return shop


@pytest.fixture
def product(shop) -> Product:
    """An active product that costs 100 (gross)."""
    tax = Tax.objects.create(rate=19)
    return Product.objects.create(name="Spade", slug="spade", sku="sku-spade", price=100, tax=tax, active=True)


def _address(**fields) -> Address:
    """An address in Germany with the victim's secret street, unless ``fields`` say otherwise."""
    values = {
        "firstname": "Victoria",
        "lastname": "Victim",
        "line1": VICTIM_SECRET,
        "city": "Berlin",
        "zip_code": "10115",
        "email": "victim@example.com",
        "country": Country.objects.get(code="de"),
    }
    values.update(fields)
    return Address.objects.create(**values)


@pytest.fixture
def victim(shop, product) -> Victim:
    """A registered customer with addresses, an order of the product, and the product twice in the cart."""
    user = User.objects.create_user(username="victim@example.com", email="victim@example.com", password="victim-pw")
    invoice_address = _address()
    shipping_address = _address(firstname="Vince")
    customer = Customer.objects.create(
        user=user,
        selected_invoice_address=invoice_address,
        selected_shipping_address=shipping_address,
        default_invoice_address=invoice_address,
        default_shipping_address=shipping_address,
    )
    Address.objects.filter(pk__in=[invoice_address.pk, shipping_address.pk]).update(customer=customer)
    order = Order.objects.create(
        user=user,
        number="V-1001",
        price=100,
        customer_firstname="Victoria",
        customer_lastname="Victim",
        customer_email="victim@example.com",
        invoice_address=_address(),
        shipping_address=_address(),
    )
    OrderItem.objects.create(order=order, product=product, product_name="Spade", product_amount=1, price_gross=100)
    cart = Cart.objects.create(user=user)
    cart_item = CartItem.objects.create(cart=cart, product=product, amount=2)
    return Victim(user, customer, invoice_address, shipping_address, order, cart, cart_item)


@pytest.fixture
def attacker(shop) -> User:
    """A registered customer of the shop without any staff rights."""
    return User.objects.create_user(username="mallory@example.com", email="mallory@example.com", password="mallory-pw")


@pytest.fixture
def attacker_client(client: Client, attacker: User) -> Client:
    """A test client logged in as the attacker."""
    client.force_login(attacker)
    return client


@pytest.fixture
def attacker_with_cart(client: Client, attacker: User, product: Product) -> Client:
    """The attacker's client, logged in and with the product once in an own cart."""
    client.force_login(attacker)
    CartItem.objects.create(cart=Cart.objects.create(user=attacker), product=product, amount=1)
    return client
