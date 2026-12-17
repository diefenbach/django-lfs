"""A variant that is for sale without a for-sale price of its own costs its parent's for-sale price. That price must not
depend on the parent's default variant: with ``Variant with the cheapest price`` the default variant is found by the
variants' prices, so the product page, the variant pages and the category page ran into a RecursionError."""

import re

import pytest
from django.urls import reverse

from lfs.catalog.models import Category, Product
from lfs.catalog.settings import (
    CATEGORY_VARIANT_CHEAPEST_PRICE,
    CHOICES_STANDARD,
    CHOICES_YES,
    PRODUCT_WITH_VARIANTS,
    VARIANT,
)

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("shop")]


@pytest.fixture(params=[CHOICES_YES, CHOICES_STANDARD], ids=["variant-for-sale", "for-sale-from-parent"])
def decking(request) -> Product:
    """Decking in the category "Decking", for sale at 40.00 (standard price 50.00), showing the variant with the
    cheapest price. Its variants "short" (12.00, for sale at 8.00) and "long" (60.00) are for sale (by their own
    setting or the parent's); "long" has no for-sale price of its own."""
    decking = Product.objects.create(
        name="Decking",
        slug="decking",
        price=50,
        for_sale=True,
        for_sale_price=40,
        sub_type=PRODUCT_WITH_VARIANTS,
        category_variant=CATEGORY_VARIANT_CHEAPEST_PRICE,
        active=True,
    )
    for position, (name, price, for_sale_price) in enumerate((("short", 12, 8), ("long", 60, None)), start=1):
        Product.objects.create(
            name=name,
            slug=name,
            parent=decking,
            sub_type=VARIANT,
            active=True,
            active_name=True,
            active_price=True,
            price=price,
            active_for_sale=request.param,
            active_for_sale_price=for_sale_price is not None,
            for_sale_price=for_sale_price or 0,
            variant_position=position,
        )
    Category.objects.create(name="Decking", slug="decking").products.add(decking)
    return decking


def test_a_variant_without_its_own_for_sale_price_costs_the_parents_for_sale_price(decking):
    assert Product.objects.get(slug="long").get_price_net(None) == 40.0
    assert Product.objects.get(slug="short").get_price_net(None) == 8.0


def test_the_product_shows_its_cheapest_variant(decking):
    assert decking.get_default_variant().slug == "short"
    assert decking.get_price_net(None) == 8.0


@pytest.mark.parametrize("slug", ["decking", "short", "long"])
def test_the_product_and_variant_pages_show(client, decking, slug):
    response = client.get(reverse("lfs_product", args=[slug]))

    assert response.status_code == 200
    assert "Decking" in response.content.decode()


def test_the_category_page_shows_the_cheapest_variant(client, decking):
    html = client.get(reverse("lfs_category", args=["decking"])).content.decode()

    assert re.search(r'<h3 class="product-title"><a [^>]*href="/product/([^/"]+)/?"', html)[1] == "short"
    price = re.search(r'<div class="product-price">(.*?)<div class="price-disclaimer">', html, re.S)[1]
    assert "8.00 EUR" in " ".join(re.sub(r"<[^>]+>", " ", price).split())
