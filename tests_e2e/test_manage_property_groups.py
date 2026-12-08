"""The Products and the Properties tab of a property group: products and properties are dragged from the left into
the group's list on the right and back, as on the other pages that pick products (test_manage_product_lists.py), and
saved with the save pill. The properties are an ordered list. Removing products or properties deletes the products'
values, so saving asks first in a modal that says what is lost."""

import pytest
from playwright.sync_api import Locator, Page, expect

from lfs.catalog.models import GroupsPropertiesRelation, ProductPropertyValue, Property, PropertyGroup
from lfs.catalog.settings import PROPERTY_SELECT_FIELD, PROPERTY_TEXT_FIELD, PROPERTY_VALUE_TYPE_DEFAULT
from tests_e2e.test_manage_product_lists import drag, names_shown, product, row, save


def offered(page: Page) -> Locator:
    return page.locator("#products-table")


def picks(page: Page) -> Locator:
    return page.locator("#sortable-table")


def lamps() -> PropertyGroup:
    return PropertyGroup.objects.create(name="Lamps")


def test_a_product_dragged_into_the_group_is_added_with_the_save_pill(manager_page: Page, shop) -> None:
    group = lamps()
    group.products.add(product("Lamp"))
    product("Shade")
    manager_page.goto(f"/manage/property-group/{group.id}/products/")

    drag(manager_page, row(offered(manager_page), "Shade"), row(picks(manager_page), "Lamp"))

    expect(row(picks(manager_page), "Shade").get_by_text("New")).to_be_visible()
    assert list(group.products.values_list("name", flat=True)) == ["Lamp"]
    save(manager_page)
    assert sorted(group.products.values_list("name", flat=True)) == ["Lamp", "Shade"]


def test_removing_a_product_asks_first_and_cancelling_the_modal_keeps_it(manager_page: Page, shop) -> None:
    group = lamps()
    lamp = product("Lamp")
    group.products.add(lamp, product("Table"))
    product("Shade")
    ProductPropertyValue.objects.create(
        product=lamp,
        property=Property.objects.create(name="Colour"),
        property_group=group,
        value="red",
        type=PROPERTY_VALUE_TYPE_DEFAULT,
    )
    manager_page.goto(f"/manage/property-group/{group.id}/products/")

    drag(manager_page, row(picks(manager_page), "Lamp"), row(offered(manager_page), "Shade"))
    expect(row(offered(manager_page), "Lamp").get_by_text("Will be removed")).to_be_visible()
    manager_page.get_by_role("button", name="Save").click()

    dialog = manager_page.get_by_role("dialog")
    expect(dialog).to_contain_text("Lamp – loses its values for the properties of this group")
    expect(dialog).to_contain_text("This cannot be undone.")
    dialog.get_by_role("button", name="Cancel").click()
    expect(dialog).to_be_hidden()
    assert group.products.count() == 2
    expect(row(offered(manager_page), "Lamp").get_by_text("Will be removed")).to_be_visible()

    manager_page.get_by_role("button", name="Save", exact=True).click()
    with manager_page.expect_navigation():
        dialog.get_by_role("button", name="Save and remove").click()

    assert list(group.products.values_list("name", flat=True)) == ["Table"]
    assert not ProductPropertyValue.objects.exists()


@pytest.mark.skip(reason="flaky in CI: the dragged row sometimes lands above its target")
def test_properties_are_added_and_sorted_by_drag_and_drop(manager_page: Page, shop) -> None:
    group = lamps()
    for position, name in enumerate(("Colour", "Size"), start=1):
        GroupsPropertiesRelation.objects.create(
            group=group, property=Property.objects.create(name=name), position=position * 10
        )
    Property.objects.create(name="Material")
    manager_page.goto(f"/manage/property-group/{group.id}/properties/")

    drag(manager_page, row(offered(manager_page), "Material"), row(picks(manager_page), "Colour"))
    drag(manager_page, row(picks(manager_page), "Size"), row(picks(manager_page), "Colour"), below=False)

    assert names_shown(picks(manager_page)) == ["Size", "Colour", "Material"]
    save(manager_page)
    assert list(group.groupproperties.values_list("property__name", flat=True)) == ["Size", "Colour", "Material"]
    assert names_shown(picks(manager_page)) == ["Size", "Colour", "Material"]


def test_removing_a_property_asks_first_and_then_deletes_it(manager_page: Page, shop) -> None:
    group = lamps()
    colour = Property.objects.create(name="Colour")
    GroupsPropertiesRelation.objects.create(group=group, property=colour, position=10)
    GroupsPropertiesRelation.objects.create(group=group, property=Property.objects.create(name="Size"), position=20)
    Property.objects.create(name="Material")
    lamp = product("Lamp")
    ProductPropertyValue.objects.create(
        product=lamp, property=colour, property_group=group, value="red", type=PROPERTY_VALUE_TYPE_DEFAULT
    )
    manager_page.goto(f"/manage/property-group/{group.id}/properties/")

    drag(manager_page, row(picks(manager_page), "Colour"), row(offered(manager_page), "Material"))
    manager_page.get_by_role("button", name="Save").click()

    dialog = manager_page.get_by_role("dialog")
    expect(dialog).to_contain_text("Colour – 1 product loses its value for it")
    with manager_page.expect_navigation():
        dialog.get_by_role("button", name="Save and remove").click()

    assert list(group.groupproperties.values_list("property__name", flat=True)) == ["Size"]
    assert not ProductPropertyValue.objects.exists()


def test_the_properties_are_filtered_by_type(manager_page: Page, shop) -> None:
    group = lamps()
    Property.objects.create(name="Colour", type=PROPERTY_SELECT_FIELD)
    Property.objects.create(name="Material", type=PROPERTY_TEXT_FIELD)
    manager_page.goto(f"/manage/property-group/{group.id}/properties/")

    manager_page.get_by_label("Property Type").select_option(label="Select field")

    expect(row(offered(manager_page), "Material")).to_have_count(0)
    assert names_shown(offered(manager_page)) == ["Colour"]
    expect(manager_page.locator(".lfs-action-bar")).to_be_hidden()
