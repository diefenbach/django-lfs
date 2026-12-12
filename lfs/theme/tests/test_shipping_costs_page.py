"""The VAT note below prices on the category page, in the search results and on the product page links to the page
the shop chose for its shipping costs; without such a page it is plain text. Existing shops get their page
"versandkosten" preselected by a data migration."""

import importlib
import re

import pytest
from django.apps import apps
from django.urls import reverse

from lfs.catalog.models import Category, Product
from lfs.core.utils import get_default_shop
from lfs.page.models import Page

pytestmark = pytest.mark.django_db

prefill_shipping_costs_page = importlib.import_module(
    "lfs.core.migrations.0012_prefill_shop_shipping_costs_page"
).prefill_shipping_costs_page

PAGES = {
    "category page": lambda: reverse("lfs_category", args=["tools"]),
    "search results": lambda: reverse("lfs_search") + "?q=spade",
    "product page": lambda: reverse("lfs_product", args=["spade"]),
}


@pytest.fixture(autouse=True)
def spade(shop) -> Product:
    """An active product in the category "tools" that the search finds by "spade"."""
    product = Product.objects.create(name="Spade", slug="spade", price=10, active=True)
    Category.objects.create(name="Tools", slug="tools").products.add(product)
    return product


def disclaimer(html: str) -> str:
    """Return the VAT note below the first price in ``html``."""
    return re.search(r'<div class="price-disclaimer[^"]*">(.*?)</div>', html, re.S).group(1)


def choose(page: Page | None) -> None:
    """Make ``page`` the shop's page with the shipping costs."""
    shop = get_default_shop()
    shop.shipping_costs_page = page
    shop.save()


@pytest.mark.parametrize("url", PAGES.values(), ids=PAGES.keys())
def test_the_vat_note_links_to_the_chosen_page(client, url):
    choose(Page.objects.create(title="Delivery", slug="delivery", active=True))

    note = disclaimer(client.get(url()).content.decode())

    assert 'href="/page/delivery/"' in note
    assert "*inc. VAT" in note


@pytest.mark.parametrize("url", PAGES.values(), ids=PAGES.keys())
def test_without_a_chosen_page_the_vat_note_is_plain_text(client, url):
    Page.objects.create(title="Versandkosten", slug="versandkosten", active=True)

    note = disclaimer(client.get(url()).content.decode())

    assert "<a" not in note
    assert "*inc. VAT" in note


def test_deleting_the_page_empties_the_setting_and_removes_the_link(client):
    page = Page.objects.create(title="Delivery", slug="delivery", active=True)
    choose(page)
    url = PAGES["category page"]()
    assert "<a" in disclaimer(client.get(url).content.decode())  # cached now

    page.delete()

    assert get_default_shop().shipping_costs_page is None
    assert "<a" not in disclaimer(client.get(url).content.decode())


def test_the_migration_preselects_the_page_versandkosten():
    Page.objects.create(title="Imprint", slug="impressum")
    page = Page.objects.create(title="Versandkosten", slug="versandkosten")

    prefill_shipping_costs_page(apps, None)

    assert get_default_shop().shipping_costs_page == page


def test_the_migration_leaves_the_setting_empty_without_such_a_page():
    Page.objects.create(title="Imprint", slug="impressum")

    prefill_shipping_costs_page(apps, None)

    assert get_default_shop().shipping_costs_page is None


def test_the_migration_keeps_a_page_chosen_already():
    delivery = Page.objects.create(title="Delivery", slug="delivery")
    Page.objects.create(title="Versandkosten", slug="versandkosten")
    choose(delivery)

    prefill_shipping_costs_page(apps, None)

    assert get_default_shop().shipping_costs_page == delivery
