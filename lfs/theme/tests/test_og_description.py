"""og:description: every page that has a meta description gives the same text to link previews (WhatsApp, Facebook)."""

import html
import re

import pytest
from django.urls import reverse

from lfs_theme.tests.test_category_page import categories  # noqa: F401 (fixture)
from lfs_theme.tests.test_manufacturers import manufacturer  # noqa: F401 (fixture)
from lfs_theme.tests.test_page import page  # noqa: F401 (fixture)
from lfs.catalog.models import Category, Product
from lfs.core.models import Shop
from lfs.manufacturer.models import Manufacturer
from lfs.page.models import Page

DESCRIPTION = "Buy wooden fences: fence panels & garden gates made of larch."


def descriptions(client, url: str) -> tuple[str, str]:
    """Return the page's meta description and og:description, unescaped."""
    response = client.get(url)
    assert response.status_code == 200
    page_html = response.content.decode()
    meta = re.search(r'<meta name="description" content="([^"]*)"', page_html)
    og = re.search(r'<meta property="og:description" content="([^"]*)"', page_html)
    return (html.unescape(meta.group(1)) if meta else ""), (html.unescape(og.group(1)) if og else "")


def test_category_shares_its_meta_description(client, categories):
    Category.objects.filter(slug="terraces").update(meta_description=DESCRIPTION)
    assert descriptions(client, reverse("lfs_category", kwargs={"slug": "terraces"})) == (DESCRIPTION, DESCRIPTION)


def test_category_page_two_shares_the_description_without_the_page_number(client, categories):
    """The page number belongs to the search snippet; a shared link shows the category itself."""
    Category.objects.filter(slug="terraces").update(meta_description=DESCRIPTION, active_formats=True, product_rows=1,
                                                    product_cols=1)
    categories.products.add(Product.objects.create(name="Second", slug="second", active=True, price=1))
    meta, og = descriptions(client, reverse("lfs_category", kwargs={"slug": "terraces"}) + "?start=2")
    assert meta.startswith(DESCRIPTION) and meta != DESCRIPTION
    assert og == DESCRIPTION


def test_product_shares_its_meta_description(client, categories):
    Product.objects.filter(slug="decking-board").update(meta_description=DESCRIPTION)
    assert descriptions(client, reverse("lfs_product", kwargs={"slug": "decking-board"})) == (DESCRIPTION, DESCRIPTION)


def test_page_shares_its_meta_description(client, page):
    Page.objects.filter(slug="terms").update(meta_description=DESCRIPTION)
    assert descriptions(client, reverse("lfs_page_view", kwargs={"slug": "terms"})) == (DESCRIPTION, DESCRIPTION)


def test_homepage_shares_the_shop_meta_description(client, categories):
    Shop.objects.update(meta_description=DESCRIPTION)
    assert descriptions(client, reverse("lfs_shop_view")) == (DESCRIPTION, DESCRIPTION)


def test_manufacturer_shares_its_meta_description(client, manufacturer):
    Manufacturer.objects.filter(slug="auma").update(meta_description=DESCRIPTION)
    url = reverse("lfs_manufacturer", kwargs={"slug": "auma"})
    assert descriptions(client, url) == (DESCRIPTION, DESCRIPTION)


@pytest.mark.parametrize("url_name", ["lfs_manufacturers", "lfs_contact_form"])
def test_pages_with_a_fixed_description_share_it(client, manufacturer, url_name):
    meta, og = descriptions(client, reverse(url_name))
    assert meta and og == meta


def test_no_og_description_without_a_meta_description(client, categories):
    """An empty og:description would show an empty preview instead of letting the app pick text from the page."""
    response = client.get(reverse("lfs_category", kwargs={"slug": "fences"}))
    assert 'property="og:description"' not in response.content.decode()
