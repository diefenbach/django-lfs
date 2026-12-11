"""The voucher on the check-and-pay page: the button that removes it."""

import re

from django.urls import reverse

from lfs.voucher.models import Voucher
from lfs.voucher.settings import ABSOLUTE


def test_delete_button_of_the_voucher_removes_it(checkout_client):
    """LFS removes a voucher only by POST; the button's URL is posted by checkout_check_and_pay.js."""
    Voucher.objects.create(number="GARTEN5", kind_of=ABSOLUTE, value=5, limit=None)
    data = checkout_client.post(reverse("lfs_set_voucher"), {"voucher": "GARTEN5"}).json()
    assert data["is_valid_voucher"]
    html = checkout_client.get(reverse("lfs_checkout_check_and_pay")).content.decode()
    [url] = re.findall(r'<button type="button" data-url="([^"]+)"\s+class="delete-voucher', html)

    data = checkout_client.post(url).json()

    assert "GARTEN5" not in data["voucher_inline"]
    assert "GARTEN5" not in checkout_client.get(reverse("lfs_checkout_check_and_pay")).content.decode()
