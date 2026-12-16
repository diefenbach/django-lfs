"""Without a fixed default variant ("Automatic" in the column Default of the Variants tab) the product page opens with
the variant the category variant setting chooses, so the category page, the product page reached from anywhere (a
category, the search, a search engine on the parent's URL) and the cart agree: ``Variant with the cheapest price``
opens with the cheapest deliverable variant, ``Variant with the cheapest base price`` with the one with the cheapest
base price, ``Default variant`` and ``From prices`` with the first deliverable one. A fixed (active) default variant
wins."""

import re

import pytest
from django.urls import reverse

from lfs.cart.models import CartItem
from lfs.catalog.models import Category, Product
from lfs.catalog.settings import (
    CATEGORY_VARIANT_CHEAPEST_BASE_PRICE,
    CATEGORY_VARIANT_CHEAPEST_PRICE,
    CATEGORY_VARIANT_CHEAPEST_PRICES,
    CATEGORY_VARIANT_DEFAULT,
    CHOICES_YES,
    PRODUCT_WITH_VARIANTS,
    VARIANT,
)

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("shop")]


@pytest.fixture
def fence() -> Product:
    """A fence in the category "Fences" with three active variants in stock, priced per metre (base price), in this
    order: "long" (30.00, 5 m: 6.00 per m), "medium" (20.00, 10 m: 2.00 per m) and "short" (10.00, 1 m: 10.00 per
    m). So the first variant, the cheapest and the one with the cheapest base price are three different ones."""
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
    for position, (name, price, metres) in enumerate((("long", 30, 5), ("medium", 20, 10), ("short", 10, 1)), 1):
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


def set_category_variant(fence: Product, category_variant: int | None) -> None:
    fence.category_variant = category_variant
    fence.save()


def product_page(client, slug: str = "fence") -> str:
    """The variant the product page opens with: its title and the variant checked in the variant list must agree."""
    html = client.get(reverse("lfs_product", args=[slug])).content.decode()
    title = " ".join(re.search(r'<h1 class="product-title">(.*?)</h1>', html, re.S)[1].split())
    checked = re.search(
        r'name="variant_id" value="\d+" checked>\s*<span class="variant-values"><small '
        r'class="variant-name">([^<]+)</small>',
        html,
    )[1]
    assert title == checked
    return title


def category_card(client) -> str:
    """The slug of the variant the category page links the fence to."""
    html = client.get(reverse("lfs_category", args=["fences"])).content.decode()
    return re.search(r'<h3 class="product-title"><a [^>]*href="/product/([^/"]+)/?"', html)[1]


@pytest.mark.parametrize(
    "category_variant, shown",
    [
        (CATEGORY_VARIANT_DEFAULT, "long"),
        (None, "long"),
        (CATEGORY_VARIANT_CHEAPEST_PRICES, "long"),
        (CATEGORY_VARIANT_CHEAPEST_PRICE, "short"),
        (CATEGORY_VARIANT_CHEAPEST_BASE_PRICE, "medium"),
    ],
)
def test_the_product_page_opens_with_the_variant_the_category_page_shows(client, fence, category_variant, shown):
    """Bug: with "Variant with the cheapest price" the category page showed (and linked) the cheapest variant, but the
    product's own URL, as a search engine or the shop search reach it, opened with the first one at another price."""
    set_category_variant(fence, category_variant)

    assert (category_card(client), product_page(client)) == (shown, shown)


@pytest.mark.parametrize("category_variant", [CATEGORY_VARIANT_CHEAPEST_PRICE, CATEGORY_VARIANT_CHEAPEST_BASE_PRICE])
def test_a_fixed_default_variant_wins_on_the_product_page(client, fence, category_variant):
    """A default variant chosen in the column Default is kept, whatever the category variant setting says."""
    fence.default_variant = Product.objects.get(slug="long")
    set_category_variant(fence, category_variant)

    assert product_page(client) == "long"


def test_an_inactive_fixed_default_variant_is_passed_over_as_with_automatic(client, fence):
    """Bug: an inactive default variant fell back to the first variant, not to the one "Automatic" shows."""
    fence.default_variant = Product.objects.get(slug="medium")
    Product.objects.filter(slug="medium").update(active=False)
    set_category_variant(fence, CATEGORY_VARIANT_CHEAPEST_PRICE)

    assert product_page(client) == "short"


def test_the_variant_follows_stock_and_prices_after_the_page_was_cached(client, fence):
    """The chosen variant is cached; selling out the cheapest variant or changing a variant's price must change it
    (an order and the management save the variant)."""
    set_category_variant(fence, CATEGORY_VARIANT_CHEAPEST_PRICE)
    assert product_page(client) == "short"

    short = Product.objects.get(slug="short")
    short.decrease_stock_amount(short.stock_amount)
    assert product_page(client) == "medium"

    long = Product.objects.get(slug="long")
    long.price = 15
    long.save()
    assert product_page(client) == "long"


def test_category_pages_sort_by_the_price_of_the_variant_the_product_page_opens_with(client, fence):
    """Category pages sort by price (``effective_price``, the price of the default variant). Bug: when another
    variant became the cheapest one, the product kept the price of the variant shown before and sorted wrongly."""
    set_category_variant(fence, CATEGORY_VARIANT_CHEAPEST_PRICE)
    gate = Product.objects.create(name="Gate", slug="gate", price=7, active=True)
    Category.objects.get(slug="fences").products.add(gate)

    long = Product.objects.get(slug="long")
    long.price = 5
    long.save()

    html = client.get(reverse("lfs_category", args=["fences"])).content.decode()
    assert re.findall(r'<h3 class="product-title"><a [^>]*href="/product/([^/"]+)/?"', html) == ["long", "gate"]


def test_adding_the_product_to_the_cart_adds_the_variant_its_page_shows(client, fence):
    """The add-to-cart form of a product with variants may send the parent; the cart gets the variant it shows."""
    set_category_variant(fence, CATEGORY_VARIANT_CHEAPEST_PRICE)

    client.post(reverse("lfs_add_to_cart"), {"action": "add-to-cart", "product_id": fence.pk})

    assert [item.product.slug for item in CartItem.objects.all()] == ["short"]


def test_a_category_variant_that_names_a_variant_shows_the_default_variant(client, fence):
    """Single variants are no longer a category variant setting (migration ``catalog.0028`` sets ``Default
    variant``). Bug: a stored variant id showed that variant on category pages even when it was inactive."""
    medium = Product.objects.get(slug="medium")
    Product.objects.filter(pk=medium.pk).update(active=False)
    set_category_variant(fence, medium.pk)

    assert category_card(client) == "long"
