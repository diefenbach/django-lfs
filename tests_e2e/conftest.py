"""Fixtures for the end-to-end tests: a live server with LFS's default shop, and browser pages for a shop manager
and for a visitor.

The live server runs in a thread of the test process, so tests can prepare data through the ORM and check stored
data and sent mail (``mail.outbox``) after the browser has acted.
"""

import os
import threading
import time
from collections.abc import Iterator

import pytest
from django.conf import settings
from django.contrib.auth.models import User
from django.core.cache import cache
from django.core.handlers.wsgi import WSGIHandler
from django.core.management import call_command
from django.core.signals import request_finished, request_started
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


class _LiveServerRequests:
    """Counts the requests the live server is answering and lets it answer one at a time, through Django's request
    signals.

    The live server answers every request in a thread of its own, and with the in-memory SQLite database all these
    threads share the test's one connection (Django's ``connections_override``). Two requests at the same time (a held
    route let go while the page sends the next one, a page that loads two things at once) used that connection
    together: SQLite failed with "bad parameter or other API misuse" and the page got a server error. A shop's server
    gives every thread a connection of its own, so this is no fault of the shop.

    The live server's handlers are WSGI handlers; the test client's (``ClientHandler``) is not, and its requests end
    within the test anyway.
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        # Held from the start of a request to its end. Both signals of a request come in the thread answering it.
        self._answering = threading.Lock()
        self._thread = threading.local()
        self.running = 0
        request_started.connect(self._started)
        request_finished.connect(self._finished)

    def _started(self, sender: type, **kwargs: object) -> None:
        if issubclass(sender, WSGIHandler):
            with self._lock:
                self.running += 1
            self._answering.acquire()
            self._thread.answering = True

    def _finished(self, sender: type | None, **kwargs: object) -> None:
        if sender is not None and issubclass(sender, WSGIHandler):
            if getattr(self._thread, "answering", False):
                self._thread.answering = False
                self._answering.release()
            with self._lock:
                self.running -= 1


_live_server_requests = _LiveServerRequests()


@pytest.fixture(autouse=True)
def live_server_done_before_flush(request: pytest.FixtureRequest) -> Iterator[None]:
    """After a test with the live server, waits until the server has answered every request before the database is
    flushed.

    A request the browser sent last (a held route let go at the end, a debounced filter) is still answered by the
    server's thread while the test ends; closing the browser does not stop it. With the in-memory SQLite database
    the server shares the test's connection, and a flush running at the same time fails (``bulk_create`` in
    ``create_contenttypes`` gets no ids back) or leaves rows behind.
    """
    if "live_server" not in request.fixturenames:
        yield
        return
    # Requested here, so this fixture's teardown runs before the flush of the database.
    request.getfixturevalue("transactional_db")
    yield
    deadline = time.monotonic() + TIMEOUT_MS / 1000
    while _live_server_requests.running:
        if time.monotonic() > deadline:
            raise RuntimeError(f"The live server still answers {_live_server_requests.running} request(s).")
        time.sleep(0.01)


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
