"""A shop manager creates a product's variants from a local property, a property group, or both, and visitors can
choose them in the shop."""

import re
import pytest
from playwright.sync_api import Page, expect

from lfs.catalog.models import Product, ProductPropertyValue, Property, PropertyGroup, PropertyOption
from lfs.catalog.settings import PRODUCT_WITH_VARIANTS, PROPERTY_SELECT_FIELD
from lfs.tax.models import Tax


@pytest.fixture
def shirt(tax: Tax) -> Product:
    """A product with variants, still without any, for 20.00."""
    return Product.objects.create(
        name="Shirt", slug="shirt", sku="SHIRT", price=20, tax=tax, active=True, sub_type=PRODUCT_WITH_VARIANTS
    )


def add_local_property(page: Page, name: str, options: str) -> None:
    """Adds a property with the given comma separated options to the product on its variants tab."""
    tab = page.locator("#productTabsContent")
    count = tab.get_by_role("textbox", name="Comma separated option names").count()
    tab.get_by_role("textbox", name="New property name").fill(name)
    tab.get_by_role("button", name="Add property").click()
    option_field = tab.get_by_role("textbox", name="Comma separated option names")
    expect(option_field).to_have_count(count + 1)
    option_field.last.fill(options)
    tab.get_by_role("button", name="Add option").last.click()
    expect(tab.get_by_role("button", name="Delete", exact=True)).not_to_have_count(0)


def test_manager_creates_variants_from_a_local_property(manager_page: Page, visitor_page: Page, shirt: Product) -> None:
    manager_page.goto(f"/manage/product/{shirt.id}/variants/")
    add_local_property(manager_page, "Size", "S, M, L")
    tab = manager_page.locator("#productTabsContent")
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
    # Each variant is a radio button labelled with its name, size and price.
    variants = visitor_page.get_by_role("main").get_by_role("radio")
    expect(variants).to_have_count(3)
    for size in ("S", "M", "L"):
        expect(visitor_page.get_by_role("radio", name=re.compile(rf"\b{size}\b"))).to_have_count(1)


def test_manager_creates_variants_from_a_property_group_and_a_local_property(
    manager_page: Page, shirt: Product
) -> None:
    colours = PropertyGroup.objects.create(name="Colours")
    colour = Property.objects.create(name="Colour", title="Colour", type=PROPERTY_SELECT_FIELD, variants=True)
    colours.properties.add(colour)
    for name in ("Red", "Blue"):
        PropertyOption.objects.create(name=name, property=colour)

    manager_page.goto(f"/manage/product/{shirt.id}/properties/")
    manager_page.get_by_label("Add property group").fill("Colours")
    manager_page.locator("#property-group-results").get_by_role("button", name="Colours").click()
    manager_page.get_by_role("button", name="Save", exact=True).click()
    expect(manager_page.get_by_text("Properties have been updated.")).to_be_visible()
    expect(manager_page.locator("[data-assigned-property-group]")).to_contain_text("Colours")

    manager_page.goto(f"/manage/product/{shirt.id}/variants/")
    add_local_property(manager_page, "Size", "S, M")
    tab = manager_page.locator("#productTabsContent")
    tab.get_by_role("button", name="Add variants").click()

    expect(manager_page.get_by_text("Variants have been added.", exact=True)).to_be_visible()
    variants = {
        variant.slug: sorted(
            PropertyOption.objects.get(pk=value.value).name
            for value in ProductPropertyValue.objects.filter(product=variant)
        )
        for variant in shirt.variants.all()
    }
    assert variants == {
        "shirt-s-red": ["Red", "S"],
        "shirt-m-red": ["M", "Red"],
        "shirt-s-blue": ["Blue", "S"],
        "shirt-m-blue": ["Blue", "M"],
    }
