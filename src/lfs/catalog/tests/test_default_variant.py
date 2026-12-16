"""Without a default variant chosen by the shop owner, the shop shows a product with variants by its first deliverable
active variant, so that a sold-out first variant does not make the whole product look not deliverable on the category
page and the product page."""

import re

import pytest
from django.urls import reverse

from lfs.cart.models import CartItem
from lfs.catalog.models import Category, Product
from lfs.catalog.settings import PRODUCT_WITH_VARIANTS, VARIANT

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("shop")]


@pytest.fixture
def fence() -> Product:
    """A fence in the category "Fences" with the active variants "short" (position 1, stock managed, 3 in stock),
    "medium" (position 2, 10 in stock) and "long" (position 3, 10 in stock), each with its own price, and no default
    variant chosen."""
    fence = Product.objects.create(name="Fence", slug="fence", price=1, sub_type=PRODUCT_WITH_VARIANTS, active=True)
    for position, (name, price) in enumerate((("short", 10), ("medium", 20), ("long", 30)), start=1):
        Product.objects.create(
            name=name,
            slug=name,
            parent=fence,
            sub_type=VARIANT,
            active=True,
            price=price,
            variant_position=position,
            manage_stock_amount=True,
            stock_amount=10 if name != "short" else 3,
        )
    Category.objects.create(name="Fences", slug="fences").products.add(fence)
    return fence


def sell_out(slug: str) -> None:
    """Sells the whole stock of the variant, as an order does."""
    variant = Product.objects.get(slug=slug)
    variant.decrease_stock_amount(variant.stock_amount)


def shown_in_category(client) -> str:
    """The slug of the product the category page shows for the fence."""
    html = client.get(reverse("lfs_category", args=["fences"])).content.decode()
    return re.search(r'<h3 class="product-title"><a [^>]*href="/product/([^/"]+)/?"', html)[1]


def shown_on_product_page(client) -> tuple[str, bool]:
    """The URL of the product the fence's product page shows, and whether it can be added to the cart there."""
    html = client.get(reverse("lfs_product", args=["fence"])).content.decode()
    url = re.search(r'<form id="product-form"[^>]*data-product-url="([^"]*)"', html)[1]
    return url, 'value="add-to-cart"' in html


def test_the_first_deliverable_variant_is_shown_when_the_first_one_is_sold_out(client, fence):
    sell_out("short")

    assert shown_in_category(client) == "medium"
    assert shown_on_product_page(client) == ("/product/medium/", True)


def test_without_a_deliverable_variant_the_first_active_one_is_shown(client, fence):
    for slug in ("short", "medium", "long"):
        sell_out(slug)

    assert shown_in_category(client) == "short"
    assert shown_on_product_page(client) == ("/product/short/", False)


def test_an_inactive_deliverable_variant_is_not_shown(client, fence):
    sell_out("short")
    Product.objects.filter(slug="medium").update(active=False)

    assert shown_in_category(client) == "long"


def test_the_default_variant_chosen_by_the_shop_owner_is_kept_when_it_is_sold_out(client, fence):
    fence.default_variant = Product.objects.get(slug="short")
    fence.save()
    sell_out("short")

    assert shown_in_category(client) == "short"
    assert shown_on_product_page(client) == ("/product/short/", False)


def test_the_shown_variant_follows_the_stock_after_it_was_cached(client, fence):
    """The default variant is cached; selling the last piece of it must not leave the sold-out variant shown."""
    assert shown_in_category(client) == "short"
    assert shown_on_product_page(client) == ("/product/short/", True)

    sell_out("short")

    assert shown_in_category(client) == "medium"
    assert shown_on_product_page(client) == ("/product/medium/", True)


def deactivate(slug: str, active: bool = False) -> None:
    """Deactivates (or with ``active`` activates) the variant and saves it, as the management does."""
    variant = Product.objects.get(slug=slug)
    variant.active = active
    variant.save()


def test_an_inactive_default_variant_is_replaced_by_the_first_deliverable_active_one(client, fence):
    """Bug: the shop preselected an inactive default variant on the product page and showed its price, though it
    cannot be bought."""
    fence.default_variant = Product.objects.get(slug="short")
    fence.save()
    deactivate("short")

    assert shown_in_category(client) == "medium"
    assert shown_on_product_page(client) == ("/product/medium/", True)


def test_the_parent_of_an_inactive_default_variant_can_be_added_to_the_cart(client, fence):
    """Bug: adding the parent put its inactive default variant forward, which add_to_cart refused with 404."""
    fence.default_variant = Product.objects.get(slug="short")
    fence.save()
    deactivate("short")

    client.post(reverse("lfs_add_to_cart"), {"action": "add-to-cart", "product_id": fence.id, "quantity": 1})

    assert [item.product.slug for item in CartItem.objects.all()] == ["medium"]


def test_the_shown_variant_follows_activating_and_deactivating_the_default_variant_after_it_was_cached(client, fence):
    """The default variant is cached; (de)activating the chosen one must not leave the cached choice shown."""
    fence.default_variant = Product.objects.get(slug="long")
    fence.save()
    assert shown_on_product_page(client) == ("/product/long/", True)

    deactivate("long")
    assert shown_on_product_page(client) == ("/product/short/", True)

    deactivate("long", active=True)
    assert shown_on_product_page(client) == ("/product/long/", True)
