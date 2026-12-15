"""A shop manager adds the first property through the add dialog, sees the settings that belong to a property's field
type, manages the options of a select field with the save pill (deleting one asks first), puts a property into groups
by drag and drop and sees the property groups and products that use a property."""

import re

import pytest
from playwright.sync_api import Locator, Page, expect

from lfs.catalog.models import (
    GroupsPropertiesRelation,
    Product,
    ProductPropertyValue,
    Property,
    PropertyGroup,
    PropertyOption,
)
from lfs.catalog.settings import (
    PROPERTY_NUMBER_FIELD,
    PROPERTY_SELECT_FIELD,
    PROPERTY_TEXT_FIELD,
    PROPERTY_VALUE_TYPE_DEFAULT,
)
from tests_e2e.test_manage_product_lists import drag, row


def test_manager_adds_first_property_after_a_wrong_name(manager_page: Page, shop) -> None:
    manager_page.goto("/manage/properties")
    manager_page.get_by_role("button", name="Add Your First Property").click()
    dialog = manager_page.get_by_role("dialog")

    # Blanks pass the browser's check of the required field but not the server's, which strips them.
    dialog.get_by_label("Name").fill("   ")
    dialog.get_by_role("button", name="Add Property").click()

    expect(dialog.get_by_text("This field is required.")).to_be_visible()
    expect(manager_page.get_by_role("heading", name="No Properties Found")).to_be_visible()
    expect(manager_page).to_have_url(re.compile(r"/manage/no-properties$"))

    dialog.get_by_label("Name").fill("Size")
    dialog.get_by_role("button", name="Add Property").click()

    expect(manager_page).to_have_url(re.compile(r"/manage/property/\d+/data$"))
    expect(manager_page.get_by_text("Property has been added.")).to_be_visible()
    size = Property.objects.get(name="Size")
    assert manager_page.url.endswith(f"/manage/property/{size.id}/data")


@pytest.fixture
def colour(shop) -> Property:
    """A select field property."""
    return Property.objects.create(name="Colour", title="Colour", type=PROPERTY_SELECT_FIELD)


@pytest.fixture
def width(shop) -> Property:
    """A filterable number field property."""
    return Property.objects.create(name="Width", title="Width", type=PROPERTY_NUMBER_FIELD, filterable=True)


def options_table(page: Page) -> Locator:
    """The table of the select field's options."""
    return page.locator("#options-management table")


def option_row(page: Page, name: str) -> Locator:
    """The table row of the option with the given name."""
    return options_table(page).locator("tr[data-option]").filter(has=page.locator(f'input[value="{name}"]'))


def test_select_field_shows_its_settings_and_options(manager_page: Page, colour: Property) -> None:
    PropertyOption.objects.create(property=colour, name="Red", price=1)
    manager_page.goto(f"/manage/property/{colour.id}/data")

    expect(manager_page.get_by_label("Display price")).to_be_visible()
    expect(options_table(manager_page)).to_be_visible()
    expect(option_row(manager_page, "Red")).to_be_visible()
    expect(manager_page.get_by_label("Decimal places")).to_be_hidden()


def test_manager_adds_and_renames_options_and_saves_them_with_the_save_pill(
    manager_page: Page, colour: Property
) -> None:
    PropertyOption.objects.create(property=colour, name="Red", price=1)
    manager_page.goto(f"/manage/property/{colour.id}/data")

    manager_page.get_by_placeholder("Option name").fill("Blue")
    manager_page.get_by_placeholder("0.00").fill("1.50")
    manager_page.get_by_role("button", name="Add", exact=True).click()
    option_row(manager_page, "Red").locator('input[type="text"]').fill("Dark red")

    new_row = options_table(manager_page).locator("tr[data-new]")
    expect(new_row.locator('input[type="text"]')).to_have_value("Blue")
    expect(new_row.get_by_text("New")).to_be_visible()
    assert list(colour.options.values_list("name", flat=True)) == ["Red"]
    with manager_page.expect_navigation():
        manager_page.get_by_role("button", name="Save", exact=True).click()

    expect(manager_page.get_by_text("Property has been saved.")).to_be_visible()
    assert list(colour.options.values_list("name", "price")) == [("Dark red", 1.0), ("Blue", 1.5)]


def test_deleting_an_option_marks_it_and_saving_asks_how_many_products_lose_it(
    manager_page: Page, colour: Property
) -> None:
    red = PropertyOption.objects.create(property=colour, name="Red")
    PropertyOption.objects.create(property=colour, name="Green")
    lamp = Product.objects.create(name="Lamp", slug="lamp")
    ProductPropertyValue.objects.create(
        product=lamp, property=colour, value=str(red.id), type=PROPERTY_VALUE_TYPE_DEFAULT
    )
    manager_page.goto(f"/manage/property/{colour.id}/data")
    pill = manager_page.locator(".lfs-action-bar")

    option_row(manager_page, "Red").get_by_role("button", name="Delete option").click()
    expect(option_row(manager_page, "Red").get_by_text("Will be removed")).to_be_visible()
    expect(pill).to_be_visible()
    option_row(manager_page, "Red").get_by_role("button", name="Undo").click()
    expect(option_row(manager_page, "Red").get_by_text("Will be removed")).to_be_hidden()
    expect(pill).to_be_hidden()

    option_row(manager_page, "Red").get_by_role("button", name="Delete option").click()
    pill.get_by_role("button", name="Save").click()
    dialog = manager_page.get_by_role("dialog")
    expect(dialog).to_contain_text("Red – 1 product loses this option as its value")
    expect(dialog).to_contain_text("This cannot be undone.")
    assert colour.options.count() == 2
    with manager_page.expect_navigation():
        dialog.get_by_role("button", name="Save and remove").click()

    assert list(colour.options.values_list("name", flat=True)) == ["Green"]
    assert not ProductPropertyValue.objects.exists()


def test_number_field_shows_its_settings_and_no_options(manager_page: Page, width: Property) -> None:
    manager_page.goto(f"/manage/property/{width.id}/data")

    expect(manager_page.get_by_label("Decimal places")).to_be_visible()
    expect(manager_page.get_by_label("Step type")).to_be_visible()
    expect(manager_page.get_by_label("Display price")).to_be_hidden()
    expect(options_table(manager_page)).to_have_count(0)


def test_switching_the_type_shows_its_settings_without_reload(manager_page: Page, shop) -> None:
    size = Property.objects.create(name="Size", title="Size", type=PROPERTY_TEXT_FIELD, filterable=True)
    manager_page.goto(f"/manage/property/{size.id}/data")
    expect(manager_page.get_by_label("Decimal places")).to_be_hidden()
    expect(manager_page.get_by_label("Display price")).to_be_hidden()

    manager_page.get_by_label("Type*", exact=True).select_option(label="Float field")

    expect(manager_page.get_by_label("Decimal places")).to_be_visible()
    expect(manager_page.get_by_label("Step type")).to_be_visible()
    expect(manager_page.get_by_label("Display price")).to_be_hidden()

    manager_page.get_by_label("Type*", exact=True).select_option(label="Select field")

    expect(manager_page.get_by_label("Display price")).to_be_visible()
    expect(manager_page.get_by_label("Decimal places")).to_be_hidden()
    # The options belong to a saved select field.
    expect(options_table(manager_page)).to_have_count(0)


def test_manager_sees_the_groups_and_products_of_a_property(manager_page: Page, colour: Property) -> None:
    shirts = PropertyGroup.objects.create(name="Shirts")
    GroupsPropertiesRelation.objects.create(group=shirts, property=colour)
    shirts.products.add(Product.objects.create(name="Polo shirt", slug="polo-shirt"))
    manager_page.goto(f"/manage/property/{colour.id}/data")

    manager_page.get_by_role("tab", name="Property Groups").click()
    manager_page.locator("#sortable-table").get_by_role("link", name="Shirts").dblclick()
    expect(manager_page).to_have_url(re.compile(rf"/manage/property-group/{shirts.id}/data$"))

    manager_page.go_back()
    manager_page.get_by_role("tab", name="Products").click()
    row = manager_page.get_by_role("row").filter(has_text="Polo shirt")
    expect(row).to_contain_text("Shirts")
    row.get_by_role("link", name="Polo shirt").click()
    # The sidebar's filter has a field "Name" too; the product's name is the one described as such.
    name = manager_page.get_by_role("textbox", name="Name", exact=True, description="The name of the product.")
    expect(name).to_have_value("Polo shirt")


def test_manager_puts_the_property_into_groups_and_takes_it_out_after_the_confirmation(
    manager_page: Page, colour: Property
) -> None:
    shirts = PropertyGroup.objects.create(name="Shirts")
    GroupsPropertiesRelation.objects.create(group=shirts, property=colour)
    caps = PropertyGroup.objects.create(name="Caps")
    GroupsPropertiesRelation.objects.create(group=caps, property=Property.objects.create(name="Size"), position=10)
    PropertyGroup.objects.create(name="Hats")
    polo = Product.objects.create(name="Polo shirt", slug="polo-shirt")
    ProductPropertyValue.objects.create(
        product=polo, property=colour, property_group=shirts, value="1", type=PROPERTY_VALUE_TYPE_DEFAULT
    )
    manager_page.goto(f"/manage/property/{colour.id}/property-groups")
    offered, picks = manager_page.locator("#products-table"), manager_page.locator("#sortable-table")

    drag(manager_page, row(offered, "Caps"), row(picks, "Shirts"))
    drag(manager_page, row(picks, "Shirts"), row(offered, "Hats"))
    expect(row(picks, "Caps").get_by_text("New")).to_be_visible()
    expect(row(offered, "Shirts").get_by_text("Will be removed")).to_be_visible()
    manager_page.get_by_role("button", name="Save").click()

    dialog = manager_page.get_by_role("dialog")
    expect(dialog).to_contain_text("Shirts – 1 product loses its value for “Colour”")
    with manager_page.expect_navigation():
        dialog.get_by_role("button", name="Save and remove").click()

    assert list(colour.groups.all()) == [caps]
    assert list(caps.groupproperties.values_list("property__name", flat=True)) == ["Size", "Colour"]
    assert not ProductPropertyValue.objects.exists()


def test_manager_filters_the_property_list_and_keeps_the_filter(manager_page: Page, colour: Property, width) -> None:
    material = Property.objects.create(name="Material", title="Stoff", type=PROPERTY_TEXT_FIELD, configurable=True)
    shirts = PropertyGroup.objects.create(name="Shirts")
    GroupsPropertiesRelation.objects.create(group=shirts, property=colour)
    shirts.products.add(Product.objects.create(name="Polo shirt", slug="polo-shirt"))
    manager_page.goto(f"/manage/property/{colour.id}/data")
    sidebar = manager_page.locator("#properties-list")
    expect(sidebar.get_by_role("link")).to_have_count(3)

    manager_page.get_by_label("Filter properties").select_option(label="Without products")

    expect(sidebar.get_by_role("link")).to_have_count(2)
    expect(sidebar).to_contain_text("Material")
    expect(sidebar).to_contain_text("Stoff")
    expect(manager_page).to_have_url(re.compile(r"[?&]show=without_products$"))

    manager_page.get_by_role("searchbox", name="Search properties").fill("stoff")
    expect(sidebar.get_by_role("link")).to_have_count(1)

    sidebar.get_by_role("link", name=re.compile("Material")).click()

    expect(manager_page).to_have_url(
        re.compile(rf"/manage/property/{material.id}/data\?q=stoff&show=without_products$")
    )
    expect(manager_page.get_by_label("Filter properties")).to_have_value("without_products")
    expect(sidebar.get_by_role("link")).to_have_count(1)
    expect(sidebar.locator(".active")).to_contain_text("Material")
