"""Filtering products as the product list of the management does (lfs.catalog.product_filters): by a search query,
name, SKU, type, price calculator, stock and status. Add-ons call the same function, so they find the same
products."""

import pytest

from lfs.catalog.models import Product
from lfs.catalog.product_filters import filter_products
from lfs.catalog.settings import PRODUCT_WITH_VARIANTS, STANDARD_PRODUCT, VARIANT

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("shop")]

GROSS = "lfs.gross_price.calculator.GrossPriceCalculator"  # the price calculator of the shop fixture
NET = "lfs.net_price.calculator.NetPriceCalculator"


def product(name: str, **fields) -> Product:
    """An active standard product named ``name`` with the given fields."""
    return Product.objects.create(name=name, slug=name.lower().replace(" ", "-"), **{"active": True, **fields})


def names(products) -> list[str]:
    """The names of ``products``, sorted."""
    return sorted(p.name for p in products)


def test_without_filters_all_products_are_left():
    product("Lamp")
    product("Chair", active=False)

    assert names(filter_products(Product.objects.all())) == ["Chair", "Lamp"]


def test_query_matches_the_name_or_the_sku_ignoring_case():
    product("Garden Lamp", sku="L-1")
    product("Chair", sku="LAMP-2")
    product("Desk", sku="D-1")

    assert names(filter_products(Product.objects.all(), query=" lamp ")) == ["Chair", "Garden Lamp"]


def test_name_matches_the_name_or_the_short_description_and_sku_the_sku():
    product("Lamp", sku="A-1")
    product("Chair", short_description="Fits under a lamp", sku="B-1")
    product("Desk", sku="A-2")

    assert names(filter_products(Product.objects.all(), name="lamp")) == ["Chair", "Lamp"]
    assert names(filter_products(Product.objects.all(), sku="a-")) == ["Desk", "Lamp"]
    assert names(filter_products(Product.objects.all(), name="lamp", sku="a-")) == ["Lamp"]


def test_sub_type_and_status():
    product("Lamp", sub_type=STANDARD_PRODUCT)
    product("Chair", sub_type=PRODUCT_WITH_VARIANTS)
    product("Desk", sub_type=STANDARD_PRODUCT, active=False)

    assert names(filter_products(Product.objects.all(), sub_type=PRODUCT_WITH_VARIANTS)) == ["Chair"]
    assert names(filter_products(Product.objects.all(), active=False)) == ["Desk"]
    assert names(filter_products(Product.objects.all(), active=True)) == ["Chair", "Lamp"]


def test_the_shops_price_calculator_also_matches_products_that_inherit_it():
    product("Lamp", price_calculator=GROSS)
    product("Chair", price_calculator=None)
    product("Desk", price_calculator=NET)

    assert names(filter_products(Product.objects.all(), price_calculator=GROSS)) == ["Chair", "Lamp"]
    assert names(filter_products(Product.objects.all(), price_calculator=NET)) == ["Desk"]


def test_stock_filters_list_a_product_with_variants_once_for_its_variants():
    product("Lamp", manage_stock_amount=True, stock_amount=0)
    product("Chair", manage_stock_amount=True, stock_amount=3)
    product("Desk", manage_stock_amount=True, stock_amount=50)
    vase = product("Vase", sub_type=PRODUCT_WITH_VARIANTS)
    for n, amount in enumerate((0, 2, 4)):
        product(f"Vase {n}", sub_type=VARIANT, parent=vase, manage_stock_amount=True, stock_amount=amount)
    listed = Product.objects.exclude(sub_type=VARIANT)

    assert names(filter_products(listed, out_of_stock=True)) == ["Lamp", "Vase"]
    assert names(filter_products(listed, low_stock_threshold=3)) == ["Chair", "Vase"]
    assert names(filter_products(listed, low_stock_threshold=1)) == []
