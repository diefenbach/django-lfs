"""The product title stands above the columns like a category's heading, so the right portlet column starts level with
image and buy box. product.js names a chosen variant in it from the product form, as the title lies outside the
replaced #product-inline; the end-to-end test of choosing a variant runs the script."""

import json
import re

import pytest
from django.core.management import call_command
from django.urls import reverse

from lfs.catalog.models import Product
from lfs.catalog.settings import PRODUCT_WITH_VARIANTS, VARIANT


@pytest.fixture
def shirt(db):
    """A shirt in red and green; each variant has a name of its own."""
    call_command("loaddata", "lfs_shop.xml", verbosity=0)
    shirt = Product.objects.create(name="Shirt", slug="shirt", sub_type=PRODUCT_WITH_VARIANTS, active=True, price=10)
    for position, name in enumerate(("Red", "Green")):
        Product.objects.create(
            name=f"{name} shirt",
            slug=name.lower(),
            sub_type=VARIANT,
            parent=shirt,
            active=True,
            active_name=True,
            price=10,
            variant_position=position,
        )
    return shirt


def page(client, slug: str) -> str:
    """Return the product page's HTML."""
    response = client.get(reverse("lfs_product", kwargs={"slug": slug}))
    assert response.status_code == 200
    return response.content.decode()


def headings(html: str) -> list[str]:
    """Return the text of every h1 on the page."""
    return re.findall(r"<h1\b[^>]*>\s*([^<]*?)\s*</h1>", html)


def columns(html: str) -> int:
    """Return where the row of portlet slots and content column starts."""
    return html.rindex('<div class="row">', 0, html.index('<div class="col order-3'))


def test_title_stands_once_above_the_columns(client, db):
    """Inside the content column the title pushed image and buy box below the top of the right portlet column."""
    call_command("loaddata", "lfs_shop.xml", verbosity=0)
    Product.objects.create(name="Fence board", slug="fence-board", active=True, price=10)

    html = page(client, "fence-board")

    assert headings(html) == ["Fence board"]
    assert html.index("<h1") < columns(html)


def test_product_with_variants_is_titled_with_its_default_variant(client, shirt):
    """The page shows the default variant, so the title above the columns must name it, not the parent."""
    html = page(client, "shirt")

    assert headings(html) == ["Red shirt"]
    assert html.index("<h1") < columns(html)


def test_chosen_variant_brings_its_title_for_the_heading(client, shirt):
    """product.js replaces only #product-inline; without the title in the answer the heading kept the old variant."""
    green = Product.objects.get(slug="green")

    replacement = json.loads(client.post(reverse("lfs_select_variant"), {"variant_id": green.id}).content)["product"]

    assert re.search(r'<form id="product-form"[^>]*data-product-title="([^"]*)"', replacement)[1] == "Green shirt"
    assert "<h1" not in replacement
