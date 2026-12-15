"""Prices that the management shows without the currency filter group their thousands like the filter does, so a
page never shows "1.021,96" next to "1021,96"."""

from decimal import Decimal

import pytest
from django.urls import reverse
from django.utils import translation

from lfs.catalog.models import Product
from lfs.catalog.settings import PRODUCT_WITH_VARIANTS, VARIANT
from lfs.discounts.models import Discount
from lfs.shipping.models import ShippingMethodPrice

pytestmark = pytest.mark.django_db

PRICE = Decimal("1021.96")


def get_in_german(manager, url: str) -> str:
    """The content of the management page at url, rendered in German."""
    with translation.override("de"):
        return manager.get(url, HTTP_HX_REQUEST="true").content.decode()


def test_the_delete_dialog_of_a_product_groups_its_price(manager):
    product = Product.objects.create(name="Gate", slug="gate", price=PRICE)

    content = get_in_german(manager, reverse("lfs_manage_delete_product_confirm", kwargs={"id": product.id}))

    assert "1.021,96" in content


def test_the_delete_dialog_of_an_order_groups_its_price(manager, order):
    order.price = PRICE
    order.save()

    content = get_in_german(manager, reverse("lfs_manage_delete_order_confirm", kwargs={"order_id": order.id}))

    assert "1.021,96" in content


def test_the_delete_dialog_of_a_discount_groups_its_value(manager):
    discount = Discount.objects.create(name="Big", value=PRICE)

    content = get_in_german(manager, reverse("lfs_manage_delete_discount_confirm", kwargs={"id": discount.id}))

    assert "1.021,96" in content


def test_the_data_tab_of_a_variant_groups_the_prices_of_its_parent(manager):
    parent = Product.objects.create(
        name="Gate", slug="gate", price=PRICE, for_sale_price=Decimal("2042.5"), sub_type=PRODUCT_WITH_VARIANTS
    )
    variant = Product.objects.create(name="Gate red", slug="gate-red", sub_type=VARIANT, parent=parent)

    content = get_in_german(manager, reverse("lfs_manage_product_data", kwargs={"id": variant.id}))

    assert "1.021,96 EUR" in content
    assert "2.042,50 EUR" in content


def test_the_vouchers_tab_groups_an_absolute_value(manager, voucher):
    voucher.value = PRICE
    voucher.save()

    content = get_in_german(manager, reverse("lfs_manage_voucher_group_vouchers", kwargs={"id": voucher.group.id}))

    assert "1.021,96 EUR" in content


def test_the_criteria_dialog_of_a_shipping_price_groups_the_price(manager, shipping_method):
    price = ShippingMethodPrice.objects.create(shipping_method=shipping_method, price=PRICE)

    content = get_in_german(manager, reverse("lfs_manage_shipping_price_criteria", kwargs={"price_id": price.id}))

    assert "1.021,96" in content
