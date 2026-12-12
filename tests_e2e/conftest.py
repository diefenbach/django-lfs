"""Fixtures for the end-to-end tests: a live server with LFS's default shop, and browser pages for a shop manager
and for a visitor.

The live server runs in a thread of the test process, so tests can prepare data through the ORM and check stored
data and sent mail (``mail.outbox``) after the browser has acted.
"""

import os
from collections.abc import Iterator

import pytest
from django.conf import settings
from django.contrib.auth.models import User
from django.core.cache import cache
from django.core.management import call_command
from django.test import Client
from playwright.sync_api import Browser, Page, expect

from lfs.addresses.models import Address
from lfs.catalog.models import Product
from lfs.customer.models import Customer
from lfs.core.models import Country, Shop
from lfs.core.utils import get_default_shop
from lfs.shipping.models import ShippingMethod
from lfs.tax.models import Tax

# The live server answers in milliseconds, but under load (parallel workers, a busy laptop, a slow CI runner) a step
# that submits a form can take seconds. Playwright waits this long only when a step fails, so a generous limit costs
# nothing on green runs and keeps load from failing them.
TIMEOUT_MS = 15000
# expect() has its own default of 5 s; the same limit for it.
expect.set_options(timeout=TIMEOUT_MS)

# Playwright's sync API runs an event loop in the test thread; without this Django refuses ORM calls from it.
os.environ.setdefault("DJANGO_ALLOW_ASYNC_UNSAFE", "true")


@pytest.fixture(autouse=True)
def empty_cache() -> None:
    """Start every test with an empty cache: LFS caches shops, carts and products by id, and ids repeat after the
    database is flushed between tests."""
    cache.clear()


@pytest.fixture
def shop(transactional_db: None) -> Shop:
    """LFS's default shop, selling to and shipping to every country."""
    call_command("loaddata", "lfs_shop.xml", verbosity=0)
    shop = get_default_shop()
    shop.invoice_countries.set(Country.objects.all())
    shop.shipping_countries.set(Country.objects.all())
    return shop


@pytest.fixture
def tax(shop: Shop) -> Tax:
    """A 19 % tax rate."""
    return Tax.objects.create(rate=19)


@pytest.fixture
def manager(shop: Shop) -> User:
    """A superuser, who may manage the shop."""
    return User.objects.create_superuser(username="manager", email="manager@example.com", password="manager")


@pytest.fixture
def manager_page(browser: Browser, live_server, manager: User) -> Iterator[Page]:
    """A browser page in which the manager is logged in.

    The session is created with Django's test client and handed to the browser as a cookie, so the tests do not go
    through the login form each time.
    """
    client = Client()
    client.force_login(manager)
    context = browser.new_context(base_url=live_server.url)
    context.set_default_timeout(TIMEOUT_MS)
    context.add_cookies(
        [
            {
                "name": settings.SESSION_COOKIE_NAME,
                "value": client.cookies[settings.SESSION_COOKIE_NAME].value,
                "url": live_server.url,
            }
        ]
    )
    page = context.new_page()
    yield page
    context.close()


@pytest.fixture
def visitor_page(browser: Browser, live_server, shop: Shop) -> Iterator[Page]:
    """A browser page of a visitor who is not logged in, with its own cookies."""
    context = browser.new_context(base_url=live_server.url)
    context.set_default_timeout(TIMEOUT_MS)
    page = context.new_page()
    yield page
    context.close()


@pytest.fixture
def rose_bush(tax: Tax) -> Product:
    """An active product that costs 12.50 (gross)."""
    return Product.objects.create(name="Rose Bush", slug="rose-bush", sku="rose", price=12.5, tax=tax, active=True)


@pytest.fixture
def customer(shop) -> Customer:
    """jane@example.com with the password "Secret-pass-42" and one address for invoice and shipping."""
    user = User.objects.create_user(username="jane", email="jane@example.com", password="Secret-pass-42")
    invoice = Address.objects.create(
        firstname="Jane",
        lastname="Doe",
        line1="Garden Way 1",
        zip_code="10115",
        city="Berlin",
        country=Country.objects.get(code="de"),
        phone="030 1234",
        email="jane@example.com",
    )
    shipping = Address.objects.create(
        firstname="Jane",
        lastname="Doe",
        line1="Garden Way 1",
        zip_code="10115",
        city="Berlin",
        country=Country.objects.get(code="de"),
    )
    return Customer.objects.create(user=user, selected_invoice_address=invoice, selected_shipping_address=shipping)


@pytest.fixture
def standard_shipping(tax: Tax) -> ShippingMethod:
    """The only shipping method, for 4.90 (gross); the cart can only be changed when there is one."""
    return ShippingMethod.objects.create(name="Standard", active=True, price=4.9, tax=tax)
