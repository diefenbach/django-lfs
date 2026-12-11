"""The topseller page of the shop: the explicit topsellers in their order, as product cards with prices, and the link
to it below the topseller portlet."""

import re

import pytest
from django.core.cache import cache
from django.core.management import call_command
from django.urls import reverse
from portlets.models import PortletAssignment, Slot

from lfs.catalog.models import Category, Product
from lfs.catalog.settings import PRODUCT_WITH_VARIANTS, VARIANT
from lfs.marketing.models import Topseller
from lfs.portlet.models import TopsellerPortlet


@pytest.fixture
def shop(db):
    """An empty shop; the topsellers are cached, so the cache starts and ends empty."""
    cache.clear()
    call_command("loaddata", "lfs_shop.xml", verbosity=0)
    yield
    cache.clear()


def topseller(name: str, position: int, price: int = 10, active: bool = True, **fields: object) -> Product:
    """Add a product named ``name`` as topseller at ``position``."""
    product = Product.objects.create(name=name, slug=name.lower(), active=active, price=price, **fields)
    Topseller.objects.create(product=product, position=position)
    return product


def card_titles(html: str) -> list[str]:
    """Return the names on the product cards of a page, in their order."""
    return re.findall(r'<h3 class="product-title"><a [^>]*>(.*?)</a></h3>', html)


def topseller_page(client) -> str:
    response = client.get(reverse("lfs_topseller"))
    assert response.status_code == 200
    return response.content.decode()


def test_lists_the_topsellers_in_their_order_with_prices(client, shop):
    topseller("Spade", 2, price=25)
    topseller("Rake", 1, price=12)

    html = topseller_page(client)

    assert card_titles(html) == ["Rake", "Spade"]
    assert "12.00 EUR*" in html
    assert "25.00 EUR*" in html
    assert "*inc. VAT" in html
    assert re.search(r'<h1 class="first-heading[^"]*">Topseller</h1>', html)
    assert re.search(r"<li>\s*&gt;\s*<span>Topseller</span>", html)


def test_skips_inactive_products(client, shop):
    topseller("Rake", 1)
    topseller("Spade", 2, active=False)

    assert card_titles(topseller_page(client)) == ["Rake"]


def test_shows_the_default_variant_of_a_product_with_variants(client, shop):
    parent = topseller("Hoe", 1, sub_type=PRODUCT_WITH_VARIANTS)
    Product.objects.create(
        name="Hoe small", slug="hoe-small", active=True, active_name=True, price=10, sub_type=VARIANT, parent=parent
    )

    html = topseller_page(client)

    assert card_titles(html) == ["Hoe small"]
    assert reverse("lfs_product", kwargs={"slug": "hoe-small"}) in html


def test_says_so_when_there_are_no_topsellers(client, shop):
    topseller("Spade", 1, active=False)

    html = topseller_page(client)

    assert card_titles(html) == []
    assert "There are no topsellers yet." in html


def test_the_topseller_portlet_links_to_the_page(client, shop):
    topseller("Rake", 1)
    category = Category.objects.create(name="Tools", slug="tools")
    category.products.add(Product.objects.get(slug="rake"))
    PortletAssignment.objects.create(
        slot=Slot.objects.get_or_create(name="Right")[0],
        content=category,
        portlet=TopsellerPortlet.objects.create(),
    )

    html = client.get(reverse("lfs_category", kwargs={"slug": "tools"})).content.decode()

    footer = re.search(r'<div class="topseller-portlet portlet">.*?<div class="portlet-footer">(.*?)</div>', html, re.S)
    assert footer, "no topseller portlet on the page"
    assert f'href="{reverse("lfs_topseller")}"' in footer.group(1)
