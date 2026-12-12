"""The error next to the terms checkbox on check and pay, when the shop asks for the confirmation."""

import pytest
from django.contrib.sites.models import Site
from django.core.management import call_command
from django.urls import reverse
from django.utils import translation
from lfs.catalog.models import Product
from lfs.checkout.settings import CHECKOUT_TYPE_ANON
from lfs.core.models import Shop


@pytest.fixture
def terms_client(client, db, settings):
    """A visitor with a product in the cart and an address in a shop that asks to confirm its terms."""
    call_command("loaddata", "lfs_shop.xml", verbosity=0)
    Site.objects.update_or_create(id=settings.SITE_ID, defaults={"domain": "shop.example", "name": "shop"})
    Shop.objects.update(checkout_type=CHECKOUT_TYPE_ANON, confirm_toc=True)
    board = Product.objects.create(name="Terrassendiele", slug="terrassendiele", price=10, active=True)
    client.post(reverse("lfs_add_to_cart"), {"action": "add-to-cart", "product_id": board.id, "quantity": 1})
    address = {"firstname": "Bob", "lastname": "Builder", "line1": "Main Street 1", "city": "Hamburg", "code": "20095"}
    address.update({"country": "DE", "email": "bob@example.com", "phone": "040 1234"})
    client.post(reverse("lfs_checkout_addresses"), {f"invoice-{key}": value for key, value in address.items()})
    return client


def test_unconfirmed_terms_show_the_message_as_text(terms_client):
    """django-lfs stores the error as a list; printed as is, it would be a bulleted <ul class="errorlist">."""
    with translation.override("de"):
        html = terms_client.post(reverse("lfs_checkout_check_and_pay"), {}).content.decode()

    assert '<div class="text-danger">Bitte bestätigen Sie unsere AGB</div>' in html
    assert "errorlist" not in html
