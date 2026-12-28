"""Shop start page: the featured products, else the top sellers, as cards under a heading in a grid that fits them."""

import re
from html.parser import HTMLParser

import pytest
from django.core.cache import cache
from django.core.management import call_command
from django.urls import reverse

from lfs.catalog.models import Product
from lfs.manufacturer.models import Manufacturer
from lfs.marketing.models import FeaturedProduct, Topseller
from lfs.theme.tests.test_product_cards import Cards, with_portlets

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
    names = re.findall(r'<h3 class="product-title"><a [^>]*>([^<]*)</a></h3>', html)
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


def start_page_columns(client) -> list[str]:
    """Return the grid classes of the start page's card columns, each card's as one sorted string."""
    cards = Cards()
    cards.feed(client.get(reverse("lfs_shop_view")).content.decode())
    return [" ".join(sorted(column)) for column in cards.columns]


@pytest.mark.parametrize(
    ("slots", "count", "classes"),
    [
        ((), 1, "col-6"),
        ((), 2, "col-6"),
        ((), 3, "col-6 col-lg-4"),
        ((), 4, "col-6 col-lg-4 col-xl-3"),
        (("Right",), 2, "col-6"),
        (("Right",), 3, "col-6 col-xl-4"),
        (("Right",), 4, "col-6 col-xl-4"),
        (("Left", "Right"), 2, "col-6"),
        (("Left", "Right"), 3, "col-6"),
        (("Left", "Right"), 4, "col-6"),
    ],
)
def test_start_page_grid_has_no_more_columns_than_products_and_the_portlet_columns_allow(
    client, topseller, slots, count, classes
):
    """With fewer products than a row holds part of the row stayed empty and the cards looked narrow; between both
    portlet columns more than two cards in a row are too narrow."""
    with_portlets(*slots)
    for position in range(count):
        product = Product.objects.create(name=f"Board {position}", slug=f"board-{position}", active=True, price=10)
        FeaturedProduct.objects.create(product=product, position=position)

    assert start_page_columns(client) == [classes] * count


def sale_band(client) -> tuple[str, list[str]] | None:
    """Return the title and the product names of the start page's sale band, None without one."""
    html = client.get(reverse("lfs_shop_view")).content.decode()
    band = re.search(r'<section class="sale-band">(.*?)</section>', html, re.S)
    if band is None:
        return None
    [title] = re.findall(r'<h2 class="sale-band-title">([^<]*)</h2>', band.group(1))
    return title, re.findall(r'<h3 class="product-title"><a [^>]*>([^<]*)</a></h3>', band.group(1))


def test_sale_band_shows_the_three_highest_discounts(client, topseller):
    """Whole prices: SQLite divides them as integers unless they are cast, which made every discount the same."""
    for name, sale_price, active in (("A", 9, True), ("B", 5, True), ("C", 7, True), ("D", 6, True), ("E", 1, False)):
        Product.objects.create(
            name=name, slug=name.lower(), active=active, price=10, for_sale=True, for_sale_price=sale_price
        )

    assert sale_band(client) == ("Sale: up to 50 % off", ["B", "D", "C"])


def test_start_page_without_sale_products_has_no_sale_band(client, topseller):
    assert sale_band(client) is None


def test_card_shows_the_manufacturer(client, topseller):
    Product.objects.update(manufacturer=Manufacturer.objects.create(name="Timber & Co", slug="timber"))

    html = client.get(reverse("lfs_shop_view")).content.decode()

    assert '<div class="product-manufacturer">Timber &amp; Co</div>' in html
