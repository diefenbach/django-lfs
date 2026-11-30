"""A shop manager gives a product a local property with options, creates its variants, and visitors can choose
them in the shop."""

import pytest
from playwright.sync_api import Page, expect

from lfs.catalog.models import Product
from lfs.catalog.settings import PRODUCT_WITH_VARIANTS
from lfs.tax.models import Tax


@pytest.fixture
def shirt(tax: Tax) -> Product:
    """A product with variants, still without any, for 20.00."""
    return Product.objects.create(
        name="Shirt", slug="shirt", sku="SHIRT", price=20, tax=tax, active=True, sub_type=PRODUCT_WITH_VARIANTS
    )


def test_manager_creates_variants_from_a_local_property(manager_page: Page, visitor_page: Page, shirt: Product) -> None:
    manager_page.goto(f"/manage/product/{shirt.id}/variants/")
    tab = manager_page.locator("#productTabsContent")
    tab.get_by_role("textbox", name="New property name").fill("Size")
    tab.get_by_role("button", name="Add property").click()
    tab.get_by_role("textbox", name="Comma separated option names").fill("S, M, L")
    tab.get_by_role("button", name="Add option").click()
    expect(tab.get_by_role("button", name="Delete", exact=True)).to_have_count(3)

    tab.get_by_role("button", name="Add variants").click()

    expect(manager_page.get_by_text("Variants have been added.", exact=True)).to_be_visible()
    assert sorted(shirt.variants.values_list("slug", flat=True)) == ["shirt-l", "shirt-m", "shirt-s"]

    # New variants are inactive; the checkbox in the "Active" column heading switches all of them on.
    tab.get_by_role("columnheader", name="Active").get_by_role("checkbox").check()
    tab.get_by_role("button", name="Save", exact=True).click()
    expect(manager_page.get_by_text("Variants have been saved.")).to_be_visible()
    assert [variant.active for variant in shirt.variants.all()] == [True, True, True]

    visitor_page.goto("/product/shirt/")
    # The variant radio buttons have no label in lfs-theme; each row names its size.
    rows = visitor_page.locator(".variants .row").filter(has=visitor_page.get_by_role("radio"))
    expect(rows).to_have_count(3)
    for size in ("S", "M", "L"):
        expect(rows.filter(has=visitor_page.get_by_text(size, exact=True))).to_have_count(1)
