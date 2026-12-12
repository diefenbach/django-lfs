"""Open redirects: an attacker sends a link to the shop whose ``next`` parameter or Referer points to their own site,
so that the victim, after logging in at the real shop, lands on a copy of it that asks for the password again.

Every place where the shop redirects to a URL it was given must stay on the shop for all spellings of a foreign URL
that browsers follow: ``//evil.example/``, ``https://evil.example/``, ``/\\evil.example``, ``https:evil.example`` and
``javascript:``. The shop has no language switch (``set_language`` is not in the URLconf), so there is none to test.
"""

import re
import time
from urllib.parse import urlsplit

import pytest
from django.contrib.auth.models import User
from django.test import Client
from django.utils.http import url_has_allowed_host_and_scheme

from lfs.catalog.models import StaticBlock
from lfs.customer.forms import sign_form_start

from .conftest import EVIL_URLS, with_token

pytestmark = pytest.mark.django_db


def assert_stays_on_site(response) -> None:
    """The response redirects, and to a page of the shop (testserver); a relative path like ``evil.example`` is a
    page of the shop too."""
    assert response.status_code in (301, 302), f"expected a redirect, got {response.status_code}"
    location = response["Location"]
    parts = urlsplit(location)
    assert parts.scheme in ("", "http", "https") and parts.netloc in ("", "testserver"), location
    assert not location.startswith(("//", "/\\")), location
    assert url_has_allowed_host_and_scheme(location, {"testserver"}), location


@pytest.fixture
def account(shop) -> User:
    return User.objects.create_user(username="joe@example.com", email="joe@example.com", password="bloggs")


@pytest.mark.parametrize("evil", EVIL_URLS)
def test_login_with_a_foreign_next_stays_in_the_shop(account, evil):
    client = Client(enforce_csrf_checks=True)
    data = {"action": "login", "username": "joe@example.com", "password": "bloggs", "next": evil}

    response = client.post("/login/", data | with_token(client))

    assert "_auth_user_id" in client.session
    assert_stays_on_site(response)


@pytest.mark.parametrize("evil", EVIL_URLS)
def test_login_link_with_a_foreign_next_stays_in_the_shop(account, evil):
    """The link ``/login/?next=<evil>`` puts ``next`` into the login form, which the customer then sends."""
    client = Client(enforce_csrf_checks=True)
    page = client.get("/login/", {"next": evil}).content.decode()
    (next_url, *_) = re.findall(r'name="next"\s+value="([^"]*)"', page)

    data = {"action": "login", "username": "joe@example.com", "password": "bloggs", "next": next_url}
    response = client.post("/login/", data | with_token(client))

    assert "_auth_user_id" in client.session
    assert_stays_on_site(response)


@pytest.mark.parametrize("evil", EVIL_URLS)
def test_login_link_with_a_foreign_referer_stays_in_the_shop(account, evil):
    client = Client(enforce_csrf_checks=True)
    page = client.get("/login/", HTTP_REFERER=evil).content.decode()
    (next_url, *_) = re.findall(r'name="next"\s+value="([^"]*)"', page)

    data = {"action": "login", "username": "joe@example.com", "password": "bloggs", "next": next_url}
    response = client.post("/login/", data | with_token(client))

    assert_stays_on_site(response)


@pytest.mark.parametrize("evil", EVIL_URLS)
def test_registration_with_a_foreign_next_stays_in_the_shop(shop, evil):
    client = Client(enforce_csrf_checks=True)
    data = {
        "action": "register",
        "email": "new@example.com",
        "password_1": "Sup3r-secret-pw",
        "password_2": "Sup3r-secret-pw",
        "started": sign_form_start(time.time() - 10),
        "next": evil,
    }

    response = client.post("/login/", data | with_token(client))

    assert User.objects.filter(email="new@example.com").exists()
    assert_stays_on_site(response)


@pytest.mark.parametrize("evil", EVIL_URLS)
def test_logout_with_a_foreign_next_stays_in_the_shop(customer_client, evil):
    response = customer_client.post("/logout/", {"next": evil} | with_token(customer_client))

    assert "_auth_user_id" not in customer_client.session
    assert_stays_on_site(response)


@pytest.mark.parametrize("evil", EVIL_URLS)
def test_set_sorting_with_a_foreign_referer_stays_in_the_shop(client, shop, evil):
    response = client.post("/set-sorting/", {"sorting": "name"}, HTTP_REFERER=evil)

    assert client.session["sorting"] == "name"
    assert_stays_on_site(response)


@pytest.mark.parametrize("evil", EVIL_URLS)
def test_add_to_cart_with_a_foreign_next_or_referer_stays_in_the_shop(client, product, evil):
    data = {"action": "add-to-cart", "product_id": product.id, "next": evil}

    response = client.post("/add-to-cart/", data, HTTP_REFERER=evil)

    assert_stays_on_site(response)
    assert response["Location"] == "/added-to-cart/"


@pytest.mark.parametrize("evil", EVIL_URLS)
def test_admin_login_with_a_foreign_next_stays_on_the_site(admin_user, evil):
    client = Client(enforce_csrf_checks=True)
    data = {"username": "admin", "password": "password", "next": evil}

    response = client.post(f"/admin/login/?next={evil}", data | with_token(client))

    assert "_auth_user_id" in client.session
    assert_stays_on_site(response)


@pytest.mark.parametrize("evil", EVIL_URLS)
def test_static_block_save_with_a_foreign_next_stays_in_the_management(manager_client, evil):
    block = StaticBlock.objects.create(name="Footer", html="<p>Hi</p>")

    response = manager_client.post(
        f"/manage/static-block/{block.id}/data?next={evil}",
        {"name": "Saved", "html": "<p>Hi</p>"} | with_token(manager_client),
    )

    block.refresh_from_db()
    assert block.name == "Saved"
    assert_stays_on_site(response)


def test_management_login_redirect_keeps_the_next_on_the_site(client, db):
    """An anonymous visitor of the management is sent to the shop's login with a ``next`` back to the page."""
    response = client.get("/manage/orders/")

    assert_stays_on_site(response)
    assert response["Location"].startswith("/login/?next=/manage/orders/")
