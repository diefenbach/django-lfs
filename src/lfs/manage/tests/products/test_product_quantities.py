"""The quantities of a product (stock amount, packing unit, base price amount) are stored with six decimal places;
the Stock and Data tabs show them as the manager entered them, without trailing zeros."""

import re
from decimal import Decimal

import pytest
from django.urls import reverse

from lfs.catalog.models import Product
from lfs.catalog.settings import PRODUCT_WITH_VARIANTS, VARIANT

pytestmark = pytest.mark.django_db


@pytest.fixture
def manager(client, admin_user):
    client.force_login(admin_user)
    return client


def input_value(html: str, name: str) -> str:
    """Return the value of the input whose name ends with ``name``."""
    tag = re.search(r'<input[^>]*name="(?:[\w-]+-)?%s"[^>]*>' % re.escape(name), html)
    assert tag, f"no input named {name}"
    return re.search(r'value="([^"]*)"', tag.group(0)).group(1)


def test_the_tabs_show_quantities_without_trailing_zeros(manager, shop):
    product = Product.objects.create(
        name="Boards",
        slug="boards",
        price=Decimal("12.5"),
        stock_amount=Decimal("12"),
        packing_unit=Decimal("1.3"),
        base_price_amount=Decimal("0.468165"),
    )

    stock = manager.get(reverse("lfs_manage_product_stock", kwargs={"id": product.id})).content.decode()
    data = manager.get(reverse("lfs_manage_product_data", kwargs={"id": product.id})).content.decode()

    assert (input_value(stock, "stock_amount"), input_value(stock, "packing_unit")) == ("12", "1.3")
    assert (input_value(data, "base_price_amount"), input_value(data, "price")) == ("0.468165", "12.50")


def test_the_stock_tab_of_a_variant_shows_the_stock_of_its_parent_without_trailing_zeros(manager, shop):
    parent = Product.objects.create(name="Boards", slug="boards", sub_type=PRODUCT_WITH_VARIANTS, stock_amount=12)
    variant = Product.objects.create(name="Boards S", slug="boards-s", sub_type=VARIANT, parent=parent)

    html = manager.get(reverse("lfs_manage_product_stock", kwargs={"id": variant.id})).content.decode()

    assert re.search(r'form-control-plaintext">\s*12\s*</span>', html)
