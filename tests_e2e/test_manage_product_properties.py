"""A shop manager works on the Properties tab of a product, which is saved at once: picks a property group in the
search, enters its values and saves both; marks a group for removal, takes it back, and confirms the removal when
saving; checks options of a select field with many options; and edits a property of the tab and goes back to it."""

import re

import pytest
from playwright.sync_api import Page, expect

from lfs.catalog.models import Product, ProductPropertyValue, Property, PropertyGroup, PropertyOption
from lfs.catalog.settings import (
    PROPERTY_SELECT_FIELD,
    PROPERTY_TEXT_FIELD,
    PROPERTY_VALUE_TYPE_DISPLAY,
    PROPERTY_VALUE_TYPE_FILTER,
)

FILTER, DISPLAY = PROPERTY_VALUE_TYPE_FILTER, PROPERTY_VALUE_TYPE_DISPLAY


@pytest.fixture
def clothes() -> PropertyGroup:
    """A group with a material shown on the product and a colour with 20 options, filterable and shown."""
    group = PropertyGroup.objects.create(name="Clothes")
    material = Property.objects.create(
        name="Material", title="Material", type=PROPERTY_TEXT_FIELD, display_on_product=True, position=1
    )
    colour = Property.objects.create(
        name="Colour",
        title="Colour",
        type=PROPERTY_SELECT_FIELD,
        filterable=True,
        display_on_product=True,
        position=2,
    )
    group.properties.add(material, through_defaults={"position": 1})
    group.properties.add(colour, through_defaults={"position": 2})
    for position in range(20):
        PropertyOption.objects.create(property=colour, name=f"Colour {position + 1:02d}", position=position)
    return group


def value_input(page: Page, value_type: int, group: PropertyGroup, name: str):
    """The input (or the group of checkboxes) for the values of ``value_type`` of the property ``name``."""
    prop = group.properties.get(name=name)
    return page.locator(f"#property-{value_type}-{group.id}-{prop.id}")


def group_row(page: Page, group: PropertyGroup):
    return page.locator(f'[data-assigned-property-group="{group.id}"]')


def test_manager_picks_a_group_enters_values_and_saves_both_at_once(
    manager_page: Page, visitor_page: Page, rose_bush: Product, clothes
) -> None:
    for name in ("Books", "Garden"):
        PropertyGroup.objects.create(name=name)
    manager_page.goto(f"/manage/product/{rose_bush.id}/properties/")
    save = manager_page.get_by_role("button", name="Save", exact=True)
    expect(save).to_be_hidden()

    manager_page.get_by_label("Add property group").fill("clo")
    results = manager_page.locator("#property-group-results").get_by_role("button")
    expect(results).to_have_text(["Clothes"])
    results.first.click()

    expect(group_row(manager_page, clothes).get_by_text("New", exact=True)).to_be_visible()
    expect(results).to_have_count(0)
    expect(save).to_be_visible()
    assert not rose_bush.property_groups.exists()

    value_input(manager_page, DISPLAY, clothes, "Material").fill("Wool")
    value_input(manager_page, FILTER, clothes, "Colour").get_by_label("Colour 02").check()
    save.click()

    expect(manager_page.get_by_text("Properties have been updated.")).to_be_visible()
    expect(group_row(manager_page, clothes).get_by_text("New", exact=True)).to_have_count(0)
    expect(value_input(manager_page, DISPLAY, clothes, "Material")).to_have_value("Wool")
    expect(value_input(manager_page, FILTER, clothes, "Colour").get_by_label("Colour 02")).to_be_checked()
    assert list(rose_bush.property_groups.all()) == [clothes]

    visitor_page.goto("/product/rose-bush/")
    expect(visitor_page.get_by_role("main")).to_contain_text("Wool")


def test_manager_marks_a_group_for_removal_takes_it_back_and_confirms_it_when_saving(
    manager_page: Page, rose_bush: Product, clothes
) -> None:
    rose_bush.property_groups.add(clothes)
    ProductPropertyValue.objects.create(
        product=rose_bush,
        property_group=clothes,
        property=clothes.properties.get(name="Material"),
        value="Wool",
        type=DISPLAY,
    )
    manager_page.goto(f"/manage/product/{rose_bush.id}/properties/")
    row = group_row(manager_page, clothes)
    material = value_input(manager_page, DISPLAY, clothes, "Material")
    save = manager_page.get_by_role("button", name="Save", exact=True)
    dialog = manager_page.locator("#lfs-modal-lg")

    removed = row.get_by_text("Will be removed")
    row.get_by_role("button", name="Remove").click()
    expect(removed).to_be_visible()
    expect(material).to_be_disabled()
    row.get_by_role("button", name="Undo").click()
    expect(removed).to_be_hidden()
    expect(material).to_be_enabled()

    row.get_by_role("button", name="Remove").click()
    save.click()
    expect(dialog).to_contain_text("Clothes – deletes 1 stored value")
    dialog.get_by_role("button", name="Cancel").click()
    expect(dialog).to_be_hidden()
    assert list(rose_bush.property_groups.all()) == [clothes]

    save.click()
    dialog.get_by_role("button", name="Save and remove").click()

    expect(manager_page.get_by_text("Properties have been updated.")).to_be_visible()
    expect(manager_page.locator("[data-assigned-property-group]")).to_have_count(0)
    expect(material).to_have_count(0)
    assert not rose_bush.property_groups.exists()
    assert not ProductPropertyValue.objects.filter(product=rose_bush).exists()


def test_manager_shows_all_options_of_a_long_list_and_checks_one_at_the_end(
    manager_page: Page, rose_bush: Product, clothes
) -> None:
    rose_bush.property_groups.add(clothes)
    manager_page.goto(f"/manage/product/{rose_bush.id}/properties/")
    colours = value_input(manager_page, DISPLAY, clothes, "Colour")
    show_all = colours.locator("xpath=following-sibling::*[1]").get_by_role("button")

    expect(show_all).to_have_text("Show all 20 options")
    show_all.click()
    expect(show_all).to_have_text("Show fewer")
    colours.get_by_label("Colour 20").check()
    manager_page.get_by_role("button", name="Save", exact=True).click()

    expect(manager_page.get_by_text("Properties have been updated.")).to_be_visible()
    shown = ProductPropertyValue.objects.filter(product=rose_bush, type=DISPLAY, property__name="Colour")
    assert [PropertyOption.objects.get(pk=v.value).name for v in shown] == ["Colour 20"]


def test_manager_edits_a_property_of_the_tab_and_goes_back_to_the_product(
    manager_page: Page, rose_bush: Product, clothes
) -> None:
    rose_bush.property_groups.add(clothes)
    manager_page.goto(f"/manage/product/{rose_bush.id}/properties/")

    manager_page.get_by_role("link", name="Material").first.click()
    expect(manager_page.get_by_role("tab", name="Data")).to_have_attribute("aria-selected", "true")
    manager_page.get_by_label("Unit").fill("g")
    manager_page.get_by_role("button", name="Save", exact=True).click()
    expect(manager_page.get_by_text("Property has been saved.")).to_be_visible()
    manager_page.get_by_role("tab", name="Products").click()
    manager_page.get_by_role("link", name="Back to Rose Bush").click()

    expect(manager_page).to_have_url(re.compile(rf"/manage/product/{rose_bush.id}/properties/$"))
    expect(group_row(manager_page, clothes)).to_be_visible()
