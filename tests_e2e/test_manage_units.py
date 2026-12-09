"""A shop manager edits the units on the Units tab of the shop settings in the browser: adds a unit, moves it with
Alt+Arrow on its handle, renames one and marks one for removal, and stores all of it with the save pill; a new unit's
trash button takes it out at once, and Cancel brings back the stored list."""

import pytest
from playwright.sync_api import Locator, Page, expect

from lfs.catalog.models import Unit
from lfs.catalog.units import unit_names

URL = "/manage/shop/units/"


@pytest.fixture
def units(shop) -> None:
    """The shop's units Stück, Paket(e) and qm."""
    Unit.objects.all().delete()
    for position, name in enumerate(["Stück", "Paket(e)", "qm"], 1):
        Unit.objects.create(name=name, position=position * 10)


def names(page: Page) -> Locator:
    return page.locator('#units [data-item] input[type="text"]')


def expect_names(page: Page, expected: list[str]) -> None:
    """Expect the list to show these names, in this order."""
    expect(names(page)).to_have_count(len(expected))
    for index, name in enumerate(expected):
        expect(names(page).nth(index)).to_have_value(name)


def row(page: Page, name: str) -> Locator:
    """The row whose name field holds ``name`` (also one typed or added on the page, which has no value attribute)."""
    values = [field.input_value() for field in names(page).all()]
    return page.locator("#units [data-item]").nth(values.index(name))


def add(page: Page, name: str) -> None:
    page.get_by_placeholder("New unit").fill(name)
    page.get_by_role("button", name="Add").click()


def test_adds_moves_renames_and_removes_units_with_one_save(manager_page: Page, units: None) -> None:
    manager_page.goto(URL)
    pill = manager_page.locator(".lfs-action-bar")
    expect(pill).to_be_hidden()

    add(manager_page, "lfm")
    expect_names(manager_page, ["Stück", "Paket(e)", "qm", "lfm"])
    expect(pill).to_be_visible()
    handle = row(manager_page, "lfm").locator("[data-item-handle]")
    handle.focus()
    handle.press("Alt+ArrowUp")
    expect_names(manager_page, ["Stück", "Paket(e)", "lfm", "qm"])
    row(manager_page, "Paket(e)").locator('input[type="text"]').fill("Paket")
    row(manager_page, "Stück").get_by_role("button", name="Remove").click()
    expect(row(manager_page, "Stück").get_by_text("Will be removed")).to_be_visible()

    pill.get_by_role("button", name="Save", exact=True).click()

    expect(manager_page.get_by_text("Units have been saved.")).to_be_visible()
    assert unit_names() == ["Paket", "lfm", "qm"]
    expect_names(manager_page, ["Paket", "lfm", "qm"])


def test_a_new_unit_is_taken_out_at_once_and_cancel_brings_back_the_stored_list(
    manager_page: Page, units: None
) -> None:
    manager_page.goto(URL)

    add(manager_page, "lfm")
    add(manager_page, "kg")
    row(manager_page, "lfm").get_by_role("button", name="Remove").click()
    expect_names(manager_page, ["Stück", "Paket(e)", "qm", "kg"])

    manager_page.locator(".lfs-action-bar").get_by_role("link", name="Cancel").click()

    expect_names(manager_page, ["Stück", "Paket(e)", "qm"])
    assert unit_names() == ["Stück", "Paket(e)", "qm"]
