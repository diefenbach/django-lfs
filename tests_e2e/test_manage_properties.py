"""A shop manager adds the first property through the add dialog: an invalid name shows the error inside the dialog
and the page keeps its layout, a valid name leads to the new property's page."""

import re

from playwright.sync_api import Page, expect

from lfs.catalog.models import Property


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
    expect(manager_page.get_by_text("Property has been created.")).to_be_visible()
    size = Property.objects.get(name="Size")
    assert manager_page.url.endswith(f"/manage/property/{size.id}/data")
