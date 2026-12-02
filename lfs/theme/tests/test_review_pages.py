"""Pages around writing a review."""

import re

import pytest
from django.contrib.contenttypes.models import ContentType
from django.core.management import call_command
from django.urls import reverse

from lfs.catalog.models import Product


@pytest.fixture
def spade(db):
    call_command("loaddata", "lfs_shop.xml", verbosity=0)
    return Product.objects.create(name="Spade", slug="spade", active=True, price=10)


def add_url(product: Product) -> str:
    return reverse("reviews_add", args=[ContentType.objects.get_for_model(Product).id, product.id])


def test_the_review_form_fills_the_row_beside_the_product(client, spade):
    """Product (3 of 12 columns) and form (6) left a quarter of the row empty on the right."""
    html = client.get(add_url(spade)).content.decode()

    row = html[html.index('class="row g-4 review-form"') :]
    product, form = re.findall(r'<div class="(col-[^"]*)">', row)[:2]
    widths = [int(re.search(r"col-lg-(\d+)", columns)[1]) for columns in (product, form)]
    assert sum(widths) == 12

