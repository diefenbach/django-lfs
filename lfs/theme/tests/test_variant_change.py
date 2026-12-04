"""Choosing a variant on the product page: product.js points the address bar at the variant and shows the server's
message in a notice. These tests cover what the script reads from the page; the script itself was checked in the
browser."""

import json
import re

import pytest
from django.core.management import call_command
from django.urls import reverse

from lfs.catalog.models import Product
from lfs.catalog.settings import PRODUCT_WITH_VARIANTS, VARIANT


@pytest.fixture
def shirt(db):
    """A shirt in red and green."""
    call_command("loaddata", "lfs_shop.xml", verbosity=0)
    shirt = Product.objects.create(name="Shirt", slug="shirt", sub_type=PRODUCT_WITH_VARIANTS, active=True, price=10)
    for position, name in enumerate(("Red", "Green")):
        Product.objects.create(
            name=f"{name} shirt",
            slug=name.lower(),
            sub_type=VARIANT,
            parent=shirt,
            active=True,
            price=10,
            variant_position=position,
        )
    return shirt


def product_url(html: str) -> str:
    """Return the URL the product form names as the shown product's."""
    return re.search(r'<form id="product-form"[^>]*data-product-url="([^"]*)"', html)[1]


def test_the_chosen_variant_brings_its_own_url_for_the_address_bar(client, shirt):
    """Without it the address bar kept the first variant: sharing or reloading showed the wrong one."""
    green = Product.objects.get(slug="green")

    response = client.post(reverse("lfs_select_variant"), {"variant_id": green.id})

    assert product_url(json.loads(response.content)["product"]) == "/product/green/"


def test_the_notice_stays_on_the_page_when_the_product_is_replaced(client, shirt):
    """product.js replaces #product-inline with the server's HTML; a notice inside it would vanish with the old variant."""
    green = Product.objects.get(slug="green")
    page = client.get(reverse("lfs_product", kwargs={"slug": "red"})).content.decode()

    replacement = json.loads(client.post(reverse("lfs_select_variant"), {"variant_id": green.id}).content)["product"]

    assert re.search(r'<div id="variant-notice"[^>]*aria-live="polite"', page)
    assert "variant-notice" not in replacement
