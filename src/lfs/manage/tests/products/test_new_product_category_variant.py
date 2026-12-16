"""A product added in the management starts with the category variant ``Cheapest prices``, so that category pages
show a product with variants "from" its cheapest price and base price instead of the price of one variant. Existing
products keep their setting."""

import re

import pytest
from django.urls import reverse

from lfs.catalog.models import Category, Product
from lfs.catalog.settings import CATEGORY_VARIANT_CHEAPEST_PRICES, PRODUCT_WITH_VARIANTS, VARIANT

pytestmark = pytest.mark.django_db


def category_price(client) -> str:
    """The text of the price of the only product on the category page of "fences", with spaces collapsed."""
    html = client.get(reverse("lfs_category", args=["fences"])).content.decode()
    price = re.search(r'<div class="product-price">(.*?)</div>', html, re.S)[1]
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", price)).strip()


def test_a_product_added_in_the_management_shows_the_cheapest_price_from_on_category_pages(client, admin_user, shop):
    """Bug (wish of 16.12.): a new product with variants showed the price of its default variant on category pages,
    though a cheaper variant exists; shop owners had to switch every new product to "Cheapest prices" by hand."""
    client.force_login(admin_user)
    client.post(
        reverse("lfs_manage_add_product"), {"sub_type": PRODUCT_WITH_VARIANTS, "name": "Fence", "slug": "fence"}
    )
    client.logout()
    fence = Product.objects.get(slug="fence")
    Product.objects.filter(pk=fence.pk).update(active=True)
    for position, price in ((1, 30), (2, 10)):
        Product.objects.create(
            slug=f"fence-{price}",
            parent=fence,
            sub_type=VARIANT,
            active=True,
            price=price,
            active_price=True,
            variant_position=position,
        )
    Category.objects.create(name="Fences", slug="fences").products.add(fence)

    assert fence.category_variant == CATEGORY_VARIANT_CHEAPEST_PRICES
    assert category_price(client).startswith("from")
    assert "10.00" in category_price(client)
