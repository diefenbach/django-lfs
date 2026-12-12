"""The checkout's login page, which LFS shows when the shop does not allow anonymous checkout only."""

import re

import pytest
from django.contrib.auth.models import User
from django.core.management import call_command
from django.urls import reverse
from django.utils import translation
from lfs.checkout.settings import CHECKOUT_TYPE_ANON, CHECKOUT_TYPE_AUTH, CHECKOUT_TYPE_SELECT
from lfs.core.models import Shop


@pytest.fixture
def shop(db):
    """The default shop."""
    call_command("loaddata", "lfs_shop.xml", verbosity=0)
    return Shop.objects.get()


def use_checkout_type(shop, checkout_type):
    shop.checkout_type = checkout_type
    shop.save()


def test_customer_logs_in_from_the_checkout_login_page_and_goes_on_to_the_addresses(client, shop):
    """The login form on the page posts back to the checkout login, which leads on to the addresses step."""
    use_checkout_type(shop, CHECKOUT_TYPE_SELECT)
    user = User.objects.create_user(username="doe@example.com", email="doe@example.com", password="secret-pw-1")
    html = client.get(reverse("lfs_checkout_login")).content.decode()
    [action] = re.findall(r'<form class="authenticate"\s+action="([^"]+)"', html)

    response = client.post(action, {"action": "login", "username": "doe@example.com", "password": "secret-pw-1"})

    assert client.session["_auth_user_id"] == str(user.pk)
    assert response["Location"] == reverse("lfs_checkout_addresses")


def test_checkout_login_page_offers_checkout_without_an_account_when_the_shop_allows_it(client, shop):
    use_checkout_type(shop, CHECKOUT_TYPE_SELECT)

    html = client.get(reverse("lfs_checkout_login")).content.decode()

    assert re.search(r'<a class="[^"]*" href="%s"' % reverse("lfs_checkout_addresses"), html)


def test_checkout_login_page_offers_no_checkout_without_an_account_when_the_shop_requires_one(client, shop):
    use_checkout_type(shop, CHECKOUT_TYPE_AUTH)

    html = client.get(reverse("lfs_checkout_login")).content.decode()

    assert 'name="username"' in html
    assert not re.search(r'<a class="[^"]*" href="%s"' % reverse("lfs_checkout_addresses"), html)


def main_heading(html: str) -> str:
    """Return the text of the page's h1."""
    [heading] = re.findall(r"<h1[^>]*>\s*(.*?)\s*</h1>", html, re.S)
    return heading


@pytest.mark.parametrize(
    ("url", "heading"),
    [(reverse("lfs_checkout_login"), "Zur Kasse"), (reverse("lfs_login"), "Anmelden oder registrieren")],
    ids=["checkout", "account"],
)
def test_login_pages_say_what_they_are_for(client, shop, url, heading):
    """„Bitte wählen Sie aus!“ above „Anmelden“ said nothing and doubled the next heading."""
    use_checkout_type(shop, CHECKOUT_TYPE_SELECT)

    with translation.override("de"):
        html = client.get(url).content.decode()

    assert main_heading(html) == heading


def test_guest_checkout_has_a_heading_of_its_own(client, shop):
    """The guest column was titled „Zur Kasse“ like its button, which read as a duplicate."""
    use_checkout_type(shop, CHECKOUT_TYPE_SELECT)

    with translation.override("de"):
        html = client.get(reverse("lfs_checkout_login")).content.decode()

    assert re.search(r"<h2[^>]*>\s*Als Gast bestellen\s*</h2>", html)


@pytest.mark.parametrize("url", [reverse("lfs_checkout_login"), reverse("lfs_login")], ids=["checkout", "account"])
def test_register_button_is_a_styled_button(client, shop, url):
    """The register button kept lfs-theme's old classes and showed as a bare grey browser button."""
    use_checkout_type(shop, CHECKOUT_TYPE_SELECT)

    html = client.get(url).content.decode()

    [button] = re.findall(r'<button type="submit"\s+class="([^"]*)">\s*Register', html)
    assert "btn" in button.split()


def test_account_login_of_a_guest_only_shop_offers_no_registration(client, shop):
    """With guest checkout only the page hides the registration, so its heading must not promise one."""
    use_checkout_type(shop, CHECKOUT_TYPE_ANON)

    with translation.override("de"):
        html = client.get(reverse("lfs_login")).content.decode()

    assert main_heading(html) == "Anmelden"
    assert "registrieren" not in main_heading(html).lower()
    assert '<h2 class="authenticate">Anmelden</h2>' not in html
