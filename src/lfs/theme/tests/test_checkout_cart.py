"""The cart on the check-and-pay page: discounts, the voucher, shipping and payment stand in rows of their own, each
marked by an icon."""

import re

from django.urls import reverse

from lfs.discounts.models import Discount
from lfs.discounts.settings import DISCOUNT_TYPE_ABSOLUTE
from lfs.voucher.models import Voucher
from lfs.voucher.settings import ABSOLUTE


def row_of(html: str, label: str) -> str:
    """Return the row of the cart that names ``label`` (such as "Shipping: Spedition")."""
    rows = re.findall(r'<div class="row align-items-center"[^>]*>(.*?)\n</div>', html, re.S)
    [row] = [row for row in rows if re.search(rf"{label}\s*</span>", row)]
    return row


def test_shipping_and_payment_rows_carry_an_icon_beside_the_chosen_method(checkout_client):
    html = checkout_client.get(reverse("lfs_checkout_check_and_pay")).content.decode()

    assert '<i class="bi bi-truck" aria-hidden="true"></i>' in row_of(html, "Shipping: Spedition")
    assert '<i class="bi bi-credit-card" aria-hidden="true"></i>' in row_of(html, "Payment: Vorkasse")


def test_discount_rows_carry_a_tag_icon_beside_the_name(checkout_client):
    Discount.objects.create(name="Vorkasserabatt", active=True, value=2, type=DISCOUNT_TYPE_ABSOLUTE)

    html = checkout_client.get(reverse("lfs_checkout_check_and_pay")).content.decode()

    assert '<i class="bi bi-tag" aria-hidden="true"></i>' in row_of(html, "Vorkasserabatt")


def test_the_voucher_row_carries_a_ticket_icon(checkout_client):
    Voucher.objects.create(number="GARTEN5", kind_of=ABSOLUTE, value=5, limit=None)
    assert checkout_client.post(reverse("lfs_set_voucher"), {"voucher": "GARTEN5"}).json()["is_valid_voucher"]

    html = checkout_client.get(reverse("lfs_checkout_check_and_pay")).content.decode()

    assert '<i class="bi bi-ticket-perforated" aria-hidden="true"></i>' in row_of(html, r"Voucher \(GARTEN5\)")
