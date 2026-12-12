"""The category variant settings ``Cheapest price``, ``Cheapest base price`` and ``Cheapest prices`` look only at the
deliverable variants of a product, like the default variant does: a sold-out variant does not set the price or the
variant a category page shows. If no variant is deliverable, all active variants count, as before."""

import re

import pytest
from django.urls import reverse

from lfs.catalog.models import Category, Product
from lfs.catalog.settings import (
    CATEGORY_VARIANT_CHEAPEST_BASE_PRICE,
    CATEGORY_VARIANT_CHEAPEST_PRICE,
    CATEGORY_VARIANT_CHEAPEST_PRICES,
    CHOICES_YES,
    PRODUCT_WITH_VARIANTS,
    VARIANT,
)

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("shop")]


@pytest.fixture
def fence() -> Product:
    """A fence in the category "Fences" with three active variants in stock, priced per metre (base price):
    "short" (10.00, 1 m: 10.00 per m), "medium" (20.00, 10 m: 2.00 per m) and "long" (30.00, 5 m: 6.00 per m)."""
    fence = Product.objects.create(
        name="Fence",
        slug="fence",
        price=1,
        sub_type=PRODUCT_WITH_VARIANTS,
        active=True,
        active_base_price=1,
        base_price_unit="m",
        base_price_amount=1,
    )
    for position, (name, price, metres) in enumerate((("short", 10, 1), ("medium", 20, 10), ("long", 30, 5)), 1):
        Product.objects.create(
            name=name,
            slug=name,
            parent=fence,
            sub_type=VARIANT,
            active=True,
            active_name=True,
            active_price=True,
            price=price,
            active_base_price=CHOICES_YES,
            base_price_unit="m",
            base_price_amount=metres,
            variant_position=position,
            manage_stock_amount=True,
            stock_amount=5,
        )
    Category.objects.create(name="Fences", slug="fences").products.add(fence)
    return fence


def sell_out(*slugs: str) -> None:
    """Sells the whole stock of the variants, as an order does."""
    for slug in slugs:
        variant = Product.objects.get(slug=slug)
        variant.decrease_stock_amount(variant.stock_amount)


def category_card(client) -> tuple[str, str]:
    """The slug of the product the category page shows for the fence, and the text of its price box."""
    html = client.get(reverse("lfs_category", args=["fences"])).content.decode()
    slug = re.search(r'<h3 class="product-title"><a [^>]*href="/product/([^/"]+)/?"', html)[1]
    price = re.search(r'<div class="product-price">(.*?)<div class="price-disclaimer">', html, re.S)[1]
    return slug, " ".join(re.sub(r"<[^>]+>", " ", price).split())


def set_category_variant(fence: Product, category_variant: int) -> None:
    fence.category_variant = category_variant
    fence.save()


@pytest.mark.parametrize(
    "category_variant, sold_out, shown",
    [
        (CATEGORY_VARIANT_CHEAPEST_PRICE, (), "short"),
        (CATEGORY_VARIANT_CHEAPEST_PRICE, ("short",), "medium"),
        (CATEGORY_VARIANT_CHEAPEST_PRICE, ("short", "medium", "long"), "short"),
        (CATEGORY_VARIANT_CHEAPEST_BASE_PRICE, (), "medium"),
        (CATEGORY_VARIANT_CHEAPEST_BASE_PRICE, ("medium",), "long"),
        (CATEGORY_VARIANT_CHEAPEST_BASE_PRICE, ("short", "medium", "long"), "medium"),
    ],
)
def test_the_cheapest_variant_shown_is_the_cheapest_deliverable_one(client, fence, category_variant, sold_out, shown):
    set_category_variant(fence, category_variant)
    sell_out(*sold_out)

    assert category_card(client)[0] == shown


@pytest.mark.parametrize(
    "sold_out, price",
    [
        ((), "from 10.00 EUR* from 2.00 EUR* / m"),
        (("short",), "from 20.00 EUR* from 2.00 EUR* / m"),
        (("medium",), "from 10.00 EUR* from 6.00 EUR* / m"),
        (("short", "medium"), "30.00 EUR* 6.00 EUR* / m"),
        (("short", "medium", "long"), "from 10.00 EUR* from 2.00 EUR* / m"),
    ],
)
def test_cheapest_prices_are_the_cheapest_of_the_deliverable_variants(client, fence, sold_out, price):
    set_category_variant(fence, CATEGORY_VARIANT_CHEAPEST_PRICES)
    sell_out(*sold_out)

    assert category_card(client)[1] == price


def test_the_cheapest_variant_follows_the_stock_after_the_page_was_cached(client, fence):
    """The category page is cached; selling the last piece of the cheapest variant must not leave it shown."""
    set_category_variant(fence, CATEGORY_VARIANT_CHEAPEST_PRICE)
    assert category_card(client)[0] == "short"

    sell_out("short")

    assert category_card(client)[0] == "medium"
