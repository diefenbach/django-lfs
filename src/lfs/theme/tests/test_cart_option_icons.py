"""The cart page: discounts stand in rows of their own, marked by an icon where the products have their image."""

import re

from django.urls import reverse

from lfs.discounts.models import Discount
from lfs.discounts.settings import DISCOUNT_TYPE_ABSOLUTE


def row_of(html: str, name: str) -> str:
    """Return the row of the cart that names ``name``."""
    [row] = [row for row in html.split('<div class="row')[1:] if re.search(rf">\s*{name}\s*<", row)]
    return row


def test_discount_rows_carry_a_tag_icon_and_product_rows_none(checkout_client):
    Discount.objects.create(name="Vorkasserabatt", active=True, value=2, type=DISCOUNT_TYPE_ABSOLUTE)

    html = checkout_client.get(reverse("lfs_cart")).content.decode()

    assert '<i class="bi bi-tag" aria-hidden="true"></i>' in row_of(html, "Vorkasserabatt")
    assert "bi-tag" not in row_of(html, "Terrassendiele")
