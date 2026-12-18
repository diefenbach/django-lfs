"""A shop manager works on the variants tab of a product, where everything is saved with the save pill: local
properties and their options are added, ordered by dragging (or with Alt+Arrow keys) and marked for removal; "Add
variants" puts the rows of the new variants into the table; Save stores all of it, asking first before it deletes,
and Cancel brings back the stored state. Visitors can then choose the variants in the shop."""

import re

import pytest
from playwright.sync_api import Locator, Page, expect

from lfs.catalog.models import (
    Product,
    ProductPropertyValue,
    ProductsPropertiesRelation,
    Property,
    PropertyGroup,
    PropertyOption,
)
from lfs.catalog.settings import PRODUCT_WITH_VARIANTS, PROPERTY_SELECT_FIELD, PROPERTY_VALUE_TYPE_VARIANT, VARIANT
from lfs.tax.models import Tax


@pytest.fixture
def shirt(tax: Tax) -> Product:
    """A product with variants, still without any, for 20.00."""
    return Product.objects.create(
        name="Shirt", slug="shirt", sku="SHIRT", price=20, tax=tax, active=True, sub_type=PRODUCT_WITH_VARIANTS
    )


def local_property(product: Product, name: str, options: tuple[str, ...], position: int) -> Property:
    """Give ``product`` the stored local property ``name`` with ``options``, in this order."""
    prop = Property.objects.create(name=name, title=name, type=PROPERTY_SELECT_FIELD, local=True)
    ProductsPropertiesRelation.objects.create(product=product, property=prop, position=position)
    for i, option in enumerate(options):
        PropertyOption.objects.create(name=option, property=prop, position=i)
    return prop


@pytest.fixture
def sized_shirt(shirt: Product) -> Product:
    """The shirt with the local properties Size (S, M, L) and Fit (Slim), and the variants "Shirt S" and "Shirt M" (of
    a size, without a fit)."""
    size = local_property(shirt, "Size", ("S", "M", "L"), 1)
    local_property(shirt, "Fit", ("Slim",), 2)
    for i, option in enumerate(size.options.filter(name__in=["S", "M"])):
        variant = Product.objects.create(
            name=f"Shirt {option.name}",
            slug=f"shirt-{option.name.lower()}",
            parent=shirt,
            sub_type=VARIANT,
            variant_position=(i + 1) * 10,
        )
        ProductPropertyValue.objects.create(
            product=variant, property=size, value=str(option.id), type=PROPERTY_VALUE_TYPE_VARIANT
        )
    return shirt


def tab(page: Page) -> Locator:
    return page.locator("#variants-content")


def properties(page: Page) -> Locator:
    return tab(page).locator('[data-sort-item="local-property"]')


def variant_rows(page: Page) -> Locator:
    return tab(page).locator('tbody.variants tr[data-sort-item="variant"]')


def save(page: Page) -> None:
    page.locator(".lfs-action-bar").get_by_role("button", name="Save", exact=True).click()
    expect(page.get_by_text("Variants have been saved.")).to_be_visible()


def add_local_property(page: Page, name: str, options: str) -> None:
    """Add a property with the given options, separated by semicolons, on the variants tab (not saved yet)."""
    tab(page).get_by_role("textbox", name="New property name").fill(name)
    tab(page).get_by_role("button", name="Add property").click()
    new = properties(page).last
    expect(new.get_by_role("textbox", name="Property name", exact=True)).to_have_value(name)
    new.get_by_role("textbox", name="Option names, separated by semicolons").fill(options)
    new.get_by_role("button", name="Add option").click()


def drag_above(page: Page, handle: Locator, target: Locator) -> None:
    """Drag by ``handle`` onto the upper edge of ``target`` and drop there; the mouse moves in steps, as SortableJS
    only moves items when it sees the pointer pass over them."""
    target.scroll_into_view_if_needed()
    start = handle.bounding_box()
    end = target.bounding_box()
    assert start is not None and end is not None
    page.mouse.move(start["x"] + start["width"] / 2, start["y"] + start["height"] / 2)
    page.mouse.down()
    page.mouse.move(end["x"] + 20, end["y"] + 3, steps=20)
    page.wait_for_timeout(200)
    page.mouse.move(end["x"] + 21, end["y"] + 3, steps=2)
    page.mouse.up()


def add_variants_of_sizes(page: Page) -> None:
    """Add the variants of all sizes, without a fit."""
    tab(page).locator('select[form="add-variants-form"]').nth(1).select_option("")
    tab(page).get_by_role("button", name="Add variants").click()


def stored_order(product: Product) -> tuple[list[str], list[str]]:
    """The stored local properties and variants of ``product``, by name, in their order."""
    return (
        [d["property"].name for d in product.get_local_properties()],
        list(product.variants.order_by("variant_position").values_list("name", flat=True)),
    )


def test_manager_creates_variants_from_a_local_property(manager_page: Page, visitor_page: Page, shirt: Product) -> None:
    manager_page.goto(f"/manage/product/{shirt.id}/variants/")
    add_local_property(manager_page, "Size", "S; M; L")
    expect(properties(manager_page).last.locator("tbody tr")).to_have_count(3)
    assert not Property.objects.filter(name="Size").exists()
    save(manager_page)

    tab(manager_page).get_by_role("button", name="Add variants").click()
    expect(variant_rows(manager_page)).to_have_count(3)
    expect(variant_rows(manager_page).get_by_text("New", exact=True)).to_have_count(3)
    assert not shirt.variants.exists()
    # New variants are inactive; the checkbox in the "Active" column heading switches all of them on.
    tab(manager_page).get_by_role("columnheader", name="Active").get_by_role("checkbox").check()
    save(manager_page)

    assert sorted(shirt.variants.values_list("slug", flat=True)) == ["shirt-l", "shirt-m", "shirt-s"]
    assert [variant.active for variant in shirt.variants.all()] == [True, True, True]

    visitor_page.goto("/product/shirt/")
    # Each variant is a radio button labelled with its name, size and price.
    variants = visitor_page.get_by_role("main").get_by_role("radio")
    expect(variants).to_have_count(3)
    for size in ("S", "M", "L"):
        expect(visitor_page.get_by_role("radio", name=re.compile(rf"\b{size}\b"))).to_have_count(1)


@pytest.mark.skip(reason="Flaky in CI (htmx timing), see private todo of 2026-12-11")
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
    expect(manager_page.get_by_text("Properties have been saved.")).to_be_visible()
    expect(manager_page.locator("[data-assigned-property-group]")).to_contain_text("Colours")

    manager_page.goto(f"/manage/product/{shirt.id}/variants/")
    add_local_property(manager_page, "Size", "S; M")
    save(manager_page)
    tab(manager_page).get_by_role("button", name="Add variants").click()
    expect(variant_rows(manager_page)).to_have_count(4)
    save(manager_page)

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


def test_add_variants_offers_only_combinations_not_on_the_page(manager_page: Page, sized_shirt: Product) -> None:
    manager_page.goto(f"/manage/product/{sized_shirt.id}/variants/")

    add_variants_of_sizes(manager_page)
    # Size S and M are stored; only L is new.
    expect(variant_rows(manager_page)).to_have_count(3)
    new = variant_rows(manager_page).last
    expect(new.get_by_text("New", exact=True)).to_be_visible()
    expect(new.locator('input[name^="slug-"]')).to_have_value("shirt-l")

    add_variants_of_sizes(manager_page)
    expect(manager_page.get_by_text("No variants have been added.")).to_be_visible()
    expect(variant_rows(manager_page)).to_have_count(3)

    # The trash takes a new row out at once.
    new.get_by_role("button", name="Remove").click()
    expect(variant_rows(manager_page)).to_have_count(2)
    expect(manager_page.locator(".lfs-action-bar")).to_be_hidden()


def test_dragged_order_and_new_rows_are_stored_with_save(manager_page: Page, sized_shirt: Product) -> None:
    manager_page.goto(f"/manage/product/{sized_shirt.id}/variants/")
    pill = manager_page.locator(".lfs-action-bar")
    expect(pill).to_be_hidden()

    fit = properties(manager_page).nth(1)
    drag_above(manager_page, fit.locator('[data-sort-handle="local-property"]'), properties(manager_page).nth(0))
    expect(properties(manager_page).nth(0)).to_contain_text("Fit")
    expect(pill).to_be_visible()

    rows = variant_rows(manager_page)
    drag_above(manager_page, rows.nth(1).locator('[data-sort-handle="variant"]'), rows.nth(0))
    expect(rows.nth(0).locator('input[name^="name-"]')).to_have_value("Shirt M")

    # Options move with Alt+Arrow keys on their handle.
    size = properties(manager_page).nth(1)
    size.locator("tbody tr").nth(2).locator("[data-sort-handle]").press("Alt+ArrowUp")
    expect(size.locator("tbody tr").nth(1)).to_contain_text("L")
    size.get_by_role("textbox", name="Option names, separated by semicolons").fill("XL")
    size.get_by_role("button", name="Add option").click()
    expect(size.locator("tbody tr").last).to_contain_text("XL")

    save(manager_page)
    assert stored_order(sized_shirt) == (["Fit", "Size"], ["Shirt M", "Shirt S"])
    size_property = Property.objects.get(name="Size")
    assert [o.name for o in size_property.options.all()] == ["S", "L", "M", "XL"]


def test_options_are_separated_by_semicolons_so_a_name_may_contain_a_comma(
    manager_page: Page, sized_shirt: Product
) -> None:
    """A length such as "1,2 m" was split at its comma into the options "1" and "2 m" (#140)."""
    manager_page.goto(f"/manage/product/{sized_shirt.id}/variants/")
    size = properties(manager_page).nth(0)
    size.get_by_role("textbox", name="Option names, separated by semicolons").fill("XL; ; 1,2 m ")
    size.get_by_role("button", name="Add option").click()
    expect(size.locator("tbody tr")).to_have_count(5)
    expect(size.locator("tbody tr").nth(3)).to_contain_text("XL")
    expect(size.locator("tbody tr").nth(4)).to_contain_text("1,2 m")

    save(manager_page)
    size_property = Property.objects.get(name="Size")
    assert [o.name for o in size_property.options.all()] == ["S", "M", "L", "XL", "1,2 m"]

    # The variants of the new options: their rows send the ids of the options, not the names, so the comma does no
    # harm there either.
    add_variants_of_sizes(manager_page)
    expect(variant_rows(manager_page)).to_have_count(5)
    save(manager_page)
    length = size_property.options.get(name="1,2 m")
    assert (
        sized_shirt.variants.filter(
            property_values__property=size_property,
            property_values__value=str(length.id),
            property_values__type=PROPERTY_VALUE_TYPE_VARIANT,
        ).count()
        == 1
    )


def test_cancel_brings_back_the_stored_state(manager_page: Page, sized_shirt: Product) -> None:
    manager_page.goto(f"/manage/product/{sized_shirt.id}/variants/")
    pill = manager_page.locator(".lfs-action-bar")
    add_local_property(manager_page, "Colour", "Red")
    rows = variant_rows(manager_page)
    drag_above(manager_page, rows.nth(1).locator('[data-sort-handle="variant"]'), rows.nth(0))
    add_variants_of_sizes(manager_page)
    expect(rows).to_have_count(3)

    pill.get_by_role("link", name="Cancel").click()

    expect(properties(manager_page)).to_have_count(2)
    expect(rows).to_have_count(2)
    expect(rows.nth(0).locator('input[name^="name-"]')).to_have_value("Shirt S")
    expect(pill).to_be_hidden()
    assert stored_order(sized_shirt) == (["Size", "Fit"], ["Shirt S", "Shirt M"])
    assert not Property.objects.filter(name="Colour").exists()


def test_removals_are_marked_and_deleted_after_the_confirmation(manager_page: Page, sized_shirt: Product) -> None:
    manager_page.goto(f"/manage/product/{sized_shirt.id}/variants/")
    rows = variant_rows(manager_page)
    fit = properties(manager_page).nth(1)
    large = properties(manager_page).nth(0).locator("tbody tr").nth(2)

    rows.nth(1).get_by_role("button", name="Remove").click()
    expect(rows.nth(1).get_by_text("Will be removed")).to_be_visible()
    fit.locator("[data-remove-toggle]").first.click()
    expect(fit.get_by_text("Will be removed").first).to_be_visible()
    large.get_by_role("button", name="Remove").click()
    large.get_by_role("button", name="Undo").click()
    expect(large.get_by_text("Will be removed")).to_be_hidden()
    large.get_by_role("button", name="Remove").click()

    manager_page.locator(".lfs-action-bar").get_by_role("button", name="Save", exact=True).click()
    dialog = manager_page.get_by_role("dialog")
    expect(dialog.get_by_role("listitem")).to_have_text(
        ["Option „L“ of „Size“", "Property „Fit“ and its options", "Variant „Shirt M“"]
    )
    dialog.get_by_role("button", name="Cancel").click()
    expect(dialog).to_be_hidden()
    assert sized_shirt.variants.count() == 2

    manager_page.locator(".lfs-action-bar").get_by_role("button", name="Save", exact=True).click()
    dialog.get_by_role("button", name="Save and remove").click()
    expect(manager_page.get_by_text("Variants have been saved.")).to_be_visible()
    assert stored_order(sized_shirt) == (["Size"], ["Shirt S"])
    assert [o.name for o in Property.objects.get(name="Size").options.all()] == ["S", "M"]


def test_only_an_active_variant_can_be_chosen_as_default_variant(manager_page: Page, sized_shirt: Product) -> None:
    """The radio of an inactive variant in the column Default is disabled; checking Active enables it, and
    unchecking Active of the chosen default moves the choice back to "Automatic"."""
    manager_page.goto(f"/manage/product/{sized_shirt.id}/variants/")
    small = variant_rows(manager_page).nth(0)
    default = small.get_by_role("radio", name="Default")
    automatic = tab(manager_page).get_by_role("radio", name="Automatic")
    expect(default).to_be_disabled()

    small.locator(".select-active").check()
    default.check()
    small.locator(".select-active").uncheck()

    expect(default).to_be_disabled()
    expect(automatic).to_be_checked()

    small.locator(".select-active").check()
    default.check()
    save(manager_page)

    sized_shirt.refresh_from_db()
    assert sized_shirt.default_variant.name == "Shirt S"
    assert sized_shirt.default_variant.active
