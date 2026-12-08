"""Every visible checkbox and radio button of the management carries Bootstrap's ``form-check-input``, so it shows in
the management's palette and lines up with its label instead of appearing as the browser's own control."""

from collections.abc import Callable
from html.parser import HTMLParser

import pytest
from django.contrib.auth.models import User
from django.urls import reverse

from lfs.catalog.models import Category, Product, Property
from lfs.catalog.settings import PRODUCT_WITH_VARIANTS, VARIANT
from lfs.discounts.models import Discount
from lfs.page.models import Page
from lfs.payment.models import PaymentMethod
from lfs.shipping.models import ShippingMethod
from lfs.voucher.models import VoucherGroup


class _ChoiceInputs(HTMLParser):
    """Collects the visible checkbox and radio inputs of a page as their attribute dicts."""

    def __init__(self) -> None:
        super().__init__()
        self.inputs: list[dict[str, str | None]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = dict(attrs)
        if tag != "input" or attributes.get("type") not in ("checkbox", "radio"):
            return
        # Inputs that only carry a value for a list (hidden, d-none) are not shown.
        if "hidden" in attributes or "d-none" in (attributes.get("class") or "").split():
            return
        self.inputs.append(attributes)


def _variant_id() -> int:
    parent = Product.objects.create(name="Apron", slug="apron", sub_type=PRODUCT_WITH_VARIANTS)
    return Product.objects.create(name="Apron red", slug="apron-red", sub_type=VARIANT, parent=parent).id


def _page_id() -> int:
    # The first page is the root page, which has no data tab.
    Page.objects.create(title="Root", slug="root")
    return Page.objects.create(title="Imprint", slug="imprint").id


def _voucher_group_id() -> int:
    creator = User.objects.get(username="admin")
    return VoucherGroup.objects.create(name="Spring", creator=creator, position=10).id


# The pages that render the boolean fields of the management's forms.
PAGES: list[tuple[str, Callable[[], int | None]]] = [
    ("lfs_manage_property", lambda: Property.objects.create(name="Colour").id),
    ("lfs_manage_product_data", lambda: Product.objects.create(name="Apron", slug="apron").id),
    ("lfs_manage_product_data", _variant_id),
    ("lfs_manage_product_stock", lambda: Product.objects.create(name="Apron", slug="apron").id),
    ("lfs_manage_product_seo", _variant_id),
    ("lfs_manage_category", lambda: Category.objects.create(name="Aprons", slug="aprons").id),
    ("lfs_manage_category_view", lambda: Category.objects.create(name="Aprons", slug="aprons").id),
    ("lfs_manage_discount", lambda: Discount.objects.create(name="Sale", value=10).id),
    ("lfs_manage_page", _page_id),
    ("lfs_manage_payment_method", lambda: PaymentMethod.objects.create(name="Invoice").id),
    ("lfs_manage_shipping_method", lambda: ShippingMethod.objects.create(name="Parcel").id),
    ("lfs_manage_shop_data", lambda: None),
    ("lfs_manage_voucher_group_vouchers", _voucher_group_id),
]


@pytest.mark.django_db
@pytest.mark.parametrize("url_name,create", PAGES)
def test_checkboxes_have_the_management_look(manager, url_name: str, create: Callable[[], int | None]):
    object_id = create()
    url = reverse(url_name, kwargs={"id": object_id}) if object_id else reverse(url_name)

    response = manager.get(url)
    parser = _ChoiceInputs()
    parser.feed(response.content.decode())

    assert parser.inputs, f"{url} shows no checkbox; the test would pass without checking anything"
    raw = [i.get("name") for i in parser.inputs if "form-check-input" not in (i.get("class") or "").split()]
    assert raw == []
