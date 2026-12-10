"""The back-in-stock form of the product page: where a product that is not deliverable shows no cart button, the
visitor can leave an e-mail address. It is part of the product form, so it also comes with a variant chosen on the
page; posted without JavaScript it reaches the subscribe view. Its script (product.js) is tested in
tests_e2e/test_back_in_stock_journey.py."""

import json
import re

import pytest
from django.core import mail
from django.core.management import call_command
from django.urls import reverse

from lfs.catalog.models import BackInStockSubscription, Product
from lfs.catalog.settings import PRODUCT_WITH_VARIANTS, VARIANT
from lfs.core.models import Shop
from lfs.core.utils import get_default_shop

pytestmark = pytest.mark.django_db

FORM = '<div class="back-in-stock '


@pytest.fixture(autouse=True)
def shop(db) -> Shop:
    """LFS's default shop with back-in-stock notifications on and a privacy page."""
    call_command("loaddata", "lfs_shop.xml", verbosity=0)
    shop = get_default_shop()
    shop.back_in_stock_notifications = True
    shop.privacy_policy_url = "/page/datenschutz/"
    shop.save()
    return shop


def page(client, product: Product) -> str:
    return client.get(product.get_absolute_url()).content.decode()


def form_of(html: str) -> str:
    """The back-in-stock form of ``html``: from its box to the end of the product form."""
    return html.split(FORM, 1)[1].split("</form>", 1)[0]


def test_a_product_that_is_not_deliverable_offers_the_form_instead_of_the_cart_button(client):
    lamp = Product.objects.create(name="Lamp", slug="lamp", active=True, deliverable=False, price=10)

    html = page(client, lamp)

    assert 'value="add-to-cart"' not in html
    form = form_of(html)
    assert f'data-url="{reverse("lfs_back_in_stock_subscribe")}"' in form
    assert f'name="back_in_stock_product_id" value="{lamp.id}"' in form
    assert re.search(r'<input[^>]*type="email"[^>]*name="back_in_stock_email"', form)
    assert f'formaction="{reverse("lfs_back_in_stock_subscribe")}"' in form
    assert '<a href="/page/datenschutz/"' in form


def test_a_product_out_of_stock_offers_the_form(client):
    vase = Product.objects.create(
        name="Vase", slug="vase", active=True, price=10, manage_stock_amount=True, stock_amount=0
    )

    assert FORM in page(client, vase)


def test_a_deliverable_product_has_no_form(client):
    lamp = Product.objects.create(name="Lamp", slug="lamp", active=True, deliverable=True, price=10)

    html = page(client, lamp)

    assert 'value="add-to-cart"' in html
    assert FORM not in html


def test_without_the_shop_switch_there_is_no_form(client, shop):
    shop.back_in_stock_notifications = False
    shop.save()
    lamp = Product.objects.create(name="Lamp", slug="lamp", active=True, deliverable=False, price=10)

    assert FORM not in page(client, lamp)


def test_without_a_privacy_page_the_form_has_no_privacy_link(client, shop):
    shop.privacy_policy_url = ""
    shop.save()
    lamp = Product.objects.create(name="Lamp", slug="lamp", active=True, deliverable=False, price=10)

    form = form_of(page(client, lamp))

    assert "Privacy policy" not in form


def test_a_variant_chosen_on_the_page_brings_the_form_for_itself(client):
    shirt = Product.objects.create(
        name="Shirt", slug="shirt", sub_type=PRODUCT_WITH_VARIANTS, active=True, deliverable=True, price=10
    )
    Product.objects.create(
        name="Red", slug="red", sub_type=VARIANT, parent=shirt, active=True, deliverable=True, variant_position=1
    )
    green = Product.objects.create(
        name="Green", slug="green", sub_type=VARIANT, parent=shirt, active=True, deliverable=False, variant_position=2
    )

    replacement = json.loads(client.post(reverse("lfs_select_variant"), {"variant_id": green.id}).content)["product"]

    assert f'name="back_in_stock_product_id" value="{green.id}"' in form_of(replacement)


def test_the_product_form_posted_without_javascript_subscribes(client):
    """The button posts the whole product form to the subscribe view (formaction): its fields must be in it."""
    lamp = Product.objects.create(name="Lamp", slug="lamp", active=True, deliverable=False, price=10)
    html = page(client, lamp)
    product_form = html.split('<form id="product-form"', 1)[1].split("</form>", 1)[0]
    fields = dict(re.findall(r'<input[^>]*type="hidden"[^>]*name="([^"]+)"[^>]*value="([^"]*)"', product_form))
    fields["back_in_stock_email"] = "jane@example.com"

    response = client.post(reverse("lfs_back_in_stock_subscribe"), fields)

    assert response["Location"] == lamp.get_absolute_url()
    assert BackInStockSubscription.objects.get().product == lamp
    assert len(mail.outbox) == 1
