"""Login, registration and the customer account in each checkout type the shop can switch to: guest only, guest or
account, account only. The theme shows registration only where an account can be used, and the account pages work
whatever the checkout type."""

import re
import time

import pytest
from django.core.management import call_command
from django.urls import reverse

from lfs.checkout.settings import CHECKOUT_TYPE_ANON, CHECKOUT_TYPE_AUTH, CHECKOUT_TYPE_SELECT
from lfs.core.models import Shop
from lfs.customer.forms import sign_form_start

ALL_TYPES = [CHECKOUT_TYPE_ANON, CHECKOUT_TYPE_SELECT, CHECKOUT_TYPE_AUTH]
TYPE_IDS = ["guest only", "guest or account", "account only"]


@pytest.fixture
def shop(db, request) -> Shop:
    """LFS's default shop with the checkout type of the test's parameter."""
    call_command("loaddata", "lfs_shop.xml", verbosity=0)
    shop = Shop.objects.get()
    shop.checkout_type = request.param
    shop.save()
    return shop


def register(client, email: str = "doe@example.com"):
    """Post the registration form of the login page, as a person does a minute after opening it."""
    return client.post(
        reverse("lfs_login"),
        {
            "action": "register",
            "email": email,
            "password_1": "Secret-pw-123",
            "password_2": "Secret-pw-123",
            "started": sign_form_start(time.time() - 60),
        },
    )


@pytest.mark.parametrize("shop", ALL_TYPES, ids=TYPE_IDS, indirect=True)
def test_login_page_offers_registration_only_where_accounts_are_used(client, shop):
    html = client.get(reverse("lfs_login")).content.decode()

    assert 'name="username"' in html
    assert ('value="register"' in html) is (shop.checkout_type != CHECKOUT_TYPE_ANON)


@pytest.mark.parametrize("shop", ALL_TYPES, ids=TYPE_IDS, indirect=True)
def test_registered_customer_reaches_every_account_page(client, shop):
    """The shop may switch to guest only after customers registered; their account pages must keep working."""
    register(client)
    assert "_auth_user_id" in client.session

    for name in ("lfs_my_account", "lfs_my_orders", "lfs_my_addresses", "lfs_my_email", "lfs_my_password"):
        response = client.get(reverse(name))
        assert response.status_code == 200, name
        assert re.search(r"<h1[^>]*>", response.content.decode()), name


@pytest.mark.parametrize(
    ("shop", "guest_button"),
    [(CHECKOUT_TYPE_SELECT, True), (CHECKOUT_TYPE_AUTH, False)],
    ids=["guest or account", "account only"],
    indirect=["shop"],
)
def test_checkout_login_offers_login_registration_and_the_guest_checkout_where_allowed(client, shop, guest_button):
    html = client.get(reverse("lfs_checkout_login")).content.decode()

    assert 'name="username"' in html
    assert 'value="register"' in html
    assert bool(re.search(r'<a class="btn[^"]*" href="%s"' % reverse("lfs_checkout_addresses"), html)) is guest_button


@pytest.mark.parametrize("shop", [CHECKOUT_TYPE_ANON], ids=["guest only"], indirect=True)
def test_guest_only_checkout_skips_the_login_page(client, shop):
    response = client.get(reverse("lfs_checkout_login"))

    assert response.status_code == 302
    assert response["Location"] == reverse("lfs_checkout_addresses")
