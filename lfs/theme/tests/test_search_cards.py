"""Cards of the search results show prices as the cards of a category do; free products say so."""

import re

import pytest
from django.core.management import call_command
from django.urls import reverse, reverse_lazy
from django.utils import translation

from lfs.catalog.models import Category, Product
from lfs.catalog.settings import CATEGORY_VARIANT_CHEAPEST_PRICES, PRODUCT_WITH_VARIANTS, VARIANT
from lfs.core.utils import get_default_shop
from lfs.page.models import Page


@pytest.fixture
def gate(db):
    """A gate with two variants for 30 and 40 whose cards show the cheapest price; the gate itself has no price, as
    products with variants often have."""
    call_command("loaddata", "lfs_shop.xml", verbosity=0)
    gate = Product.objects.create(
        name="Gartentor",
        slug="gartentor",
        active=True,
        price=0,
        sub_type=PRODUCT_WITH_VARIANTS,
        category_variant=CATEGORY_VARIANT_CHEAPEST_PRICES,
    )
    for size, price in (("100", 30), ("120", 40)):
        Product.objects.create(
            name=f"Gartentor {size}",
            slug=f"gartentor-{size}",
            active=True,
            price=price,
            sub_type=VARIANT,
            parent=gate,
            active_price=True,
        )
    return gate


def _price(html: str) -> str:
    """Return the text of the first card's price block."""
    match = re.search(r'<div class="product-price">(.*?)<div class="price-disclaimer">', html, re.S)
    assert match, "no price on the card"
    return " ".join(re.sub(r"<[^>]+>", " ", match.group(1)).split())


def test_search_card_of_a_product_with_variants_shows_the_lowest_variant_price(client, gate):
    """The search card showed the parent's own price, 0.00, where the category card says "ab 30.00"."""
    with translation.override("de"):
        html = client.get(reverse("lfs_search") + "?q=Gartentor").content.decode()

    price = _price(html)
    assert "0,00" not in price.replace("30,00", "")
    assert "30,00" in price
    assert "ab" in price


def test_net_price_note_on_search_cards_links_to_the_shipping_page(client, gate):
    """With prices without VAT the note's link had no target ("rel" held the address)."""
    Product.objects.update(price_calculator="lfs.net_price.calculator.NetPriceCalculator")
    shop = get_default_shop()
    shop.shipping_costs_page = Page.objects.create(title="Versandkosten", slug="versandkosten", active=True)
    shop.save()

    with translation.override("de"):
        html = client.get(reverse("lfs_search") + "?q=Gartentor").content.decode()

    note = re.search(r'<div class="price-disclaimer">(.*?)</div>', html, re.S).group(1)
    assert 'href="/page/versandkosten/"' in note
    assert "*exkl. MwSt." in note


@pytest.fixture
def sample(db):
    """A free sample in a category."""
    call_command("loaddata", "lfs_shop.xml", verbosity=0)
    category = Category.objects.create(name="Muster", slug="muster")
    sample = Product.objects.create(name="Handmuster Lärche", slug="handmuster-laerche", active=True, price=0)
    category.products.add(sample)
    return sample


@pytest.mark.parametrize("url", [reverse_lazy("lfs_search") + "?q=Handmuster", "/category-muster/"])
def test_cards_call_a_free_product_free_of_charge(client, sample, url):
    """A sample for 0 read "0,00 EUR*", like a missing price."""
    with translation.override("de"):
        client.get("/category-muster/")  # entering a category resets its filters; the search needs nothing
        html = client.get(str(url), HTTP_ACCEPT_LANGUAGE="de").content.decode()

    price = _price(html)
    assert "kostenlos" in price
    assert "0,00" not in price and "0.00" not in price
