"""Shop start page: the featured products, else the top sellers, as cards under a heading."""

import re
from html.parser import HTMLParser

import pytest
from django.core.cache import cache
from django.core.management import call_command
from django.urls import reverse

from lfs.catalog.models import Product
from lfs.marketing.models import FeaturedProduct, Topseller

VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}


class StretchedLinks(HTMLParser):
    """Collects, for every `a.stretched-link`, whether an ancestor is `position-relative`.

    Without such an ancestor the link's `::after` overlay covers the whole page and swallows clicks on everything
    else, such as the arrows of the carousel.
    """

    def __init__(self) -> None:
        super().__init__()
        self.stack: list[list[str]] = []
        self.contained: list[bool] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        classes = (dict(attrs).get("class") or "").split()
        if tag == "a" and "stretched-link" in classes:
            self.contained.append(any("position-relative" in c for c in self.stack))
        if tag not in VOID:
            self.stack.append(classes)

    def handle_endtag(self, tag: str) -> None:
        if tag not in VOID and self.stack:
            self.stack.pop()


@pytest.fixture(autouse=True)
def empty_cache():
    """The top sellers are cached: each test starts and ends with an empty cache."""
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def topseller(db):
    """A shop with one active topseller product."""
    call_command("loaddata", "lfs_shop.xml", verbosity=0)
    product = Product.objects.create(name="Fence", slug="fence", active=True, price=10)
    Topseller.objects.create(product=product, position=1)


def test_topseller_card_link_stays_inside_its_card(client, topseller):
    parser = StretchedLinks()
    parser.feed(client.get(reverse("lfs_shop_view")).content.decode())
    assert parser.contained == [True]


def home_cards(client) -> tuple[list[str], list[str]]:
    """Return the headings and the product names of the cards on the start page."""
    html = client.get(reverse("lfs_shop_view")).content.decode()
    headings = re.findall(r'<h2 class="home-products-title[^"]*">([^<]*)</h2>', html)
    names = re.findall(r'<h2 class="product-title"><a [^>]*>([^<]*)</a></h2>', html)
    return headings, names


def test_start_page_shows_the_featured_products_in_their_order_under_a_heading(client, topseller):
    for position, name in enumerate(["Gate", "Post", "Board"]):
        product = Product.objects.create(name=name, slug=name.lower(), active=True, price=10)
        FeaturedProduct.objects.create(product=product, position=position)

    assert home_cards(client) == (["Featured products"], ["Gate", "Post", "Board"])


def test_start_page_shows_at_most_four_featured_products_and_no_inactive_one(client, topseller):
    """The row has room for four cards; an inactive product has no page to link to."""
    for position in range(6):
        product = Product.objects.create(name=f"P{position}", slug=f"p{position}", active=position != 1, price=10)
        FeaturedProduct.objects.create(product=product, position=position)

    assert home_cards(client)[1] == ["P0", "P2", "P3", "P4"]


def test_start_page_without_featured_products_shows_the_top_sellers(client, topseller):
    assert home_cards(client) == (["Top sellers"], ["Fence"])


def test_start_page_without_featured_products_and_top_sellers_shows_no_heading(client, db):
    call_command("loaddata", "lfs_shop.xml", verbosity=0)

    assert home_cards(client) == ([], [])
