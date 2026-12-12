"""The cart on the check-and-pay page: shipping and payment stand in rows of their own, each marked by an icon."""

import re

from django.urls import reverse


def row_of(html: str, label: str) -> str:
    """Return the row of the cart that names ``label`` (such as "Shipping: Spedition")."""
    rows = re.findall(r'<div class="row align-items-center">(.*?)\n</div>', html, re.S)
    [row] = [row for row in rows if re.search(rf"{label}\s*</span>", row)]
    return row


def test_shipping_and_payment_rows_carry_an_icon_beside_the_chosen_method(checkout_client):
    html = checkout_client.get(reverse("lfs_checkout_check_and_pay")).content.decode()

    assert '<i class="bi bi-truck" aria-hidden="true"></i>' in row_of(html, "Shipping: Spedition")
    assert '<i class="bi bi-credit-card" aria-hidden="true"></i>' in row_of(html, "Payment: Vorkasse")
