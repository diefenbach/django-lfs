"""Data for the attack tests: a shop that sells to every country, a product, a registered customer with a cart, a
logged-in shop manager, and helpers that send requests with or without a valid CSRF token."""

import pytest
from django.contrib.auth.models import User
from django.middleware.csrf import _get_new_csrf_string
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

# What an attacker types into every field they control: a script tag and an attribute break-out.
SCRIPT = "<script>alert(1)</script>"
IMG = '"><img src=x onerror=alert(1)>'
PAYLOADS = [SCRIPT, IMG]

# The attacker's site in all the spellings browsers follow as another site.
EVIL_URLS = ["//evil.example/", "https://evil.example/", "/\\evil.example", "javascript:alert(1)", "https:evil.example"]


def with_token(client: Client) -> dict[str, str]:
    """Give ``client`` a CSRF cookie and return the matching form field, as a browser has after loading a form."""
    token = _get_new_csrf_string()
    client.cookies["csrftoken"] = token
    return {"csrfmiddlewaretoken": token}


@pytest.fixture
def shop(shop: Shop) -> Shop:
    """LFS's default shop, selling and shipping to every country, with a notification address for its mails."""
    shop.invoice_countries.set(Country.objects.all())
    shop.shipping_countries.set(Country.objects.all())
    shop.notification_emails = "shop@example.com"
    shop.save()
    return shop


@pytest.fixture
def product(shop: Shop) -> Product:
    """An active product that costs 100 (gross)."""
    tax = Tax.objects.create(rate=19)
    return Product.objects.create(name="Spade", slug="spade", sku="sku-spade", price=100, tax=tax, active=True)


@pytest.fixture
def customer(shop: Shop, product: Product) -> Customer:
    """A registered customer "joe" with a German invoice and shipping address, standard shipping, payment by invoice,
    and the product once in the cart."""
    user = User.objects.create_user(username="joe", password="bloggs", email="joe@example.com")
    shipping = ShippingMethod.objects.create(name="Standard", active=True, price=1, tax=product.tax)
    values = {"firstname": "John", "lastname": "Doe", "line1": "Street 42", "city": "Berlin", "zip_code": "10115"}
    germany = Country.objects.get(code="de")
    customer = Customer.objects.create(
        user=user,
        selected_shipping_method=shipping,
        selected_payment_method=PaymentMethod.objects.get(pk=BY_INVOICE),
        selected_invoice_address=Address.objects.create(
            country=germany, email="joe@example.com", phone="030 1234", **values
        ),
        selected_shipping_address=Address.objects.create(country=germany, **values),
    )
    CartItem.objects.create(cart=Cart.objects.create(user=user), product=product, amount=1)
    return customer


@pytest.fixture
def customer_client(customer: Customer) -> Client:
    """A browser of the customer, logged in, that sends CSRF tokens only when a test adds them."""
    client = Client(enforce_csrf_checks=True)
    client.login(username="joe", password="bloggs")
    return client


@pytest.fixture
def manager_client(db, admin_user: User) -> Client:
    """A browser of a shop manager (superuser), logged in, that sends CSRF tokens only when a test adds them."""
    client = Client(enforce_csrf_checks=True)
    client.force_login(admin_user)
    return client
