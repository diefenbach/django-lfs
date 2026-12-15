"""The header actions of a management page fold into one menu on a phone and stand in a row on a wide window."""

from playwright.sync_api import Page, expect

from lfs.catalog.models import Category, Product

PHONE = {"width": 390, "height": 844}


def test_header_actions_fold_into_one_menu_on_a_phone(manager_page: Page, shop) -> None:
    """The product's three header buttons took three lines on a phone."""
    rake = Product.objects.create(name="Rake", slug="rake")
    manager_page.set_viewport_size(PHONE)
    manager_page.goto(f"/manage/product/{rake.id}/data/")
    add = manager_page.get_by_role("button", name="Add Product")

    expect(add).to_be_hidden()
    manager_page.locator("#site-actions").get_by_role("button", name="Actions").click()
    expect(add).to_be_visible()
    expect(manager_page.get_by_role("button", name="Delete Product")).to_be_visible()


def test_header_actions_stand_in_a_row_on_a_wide_window(manager_page: Page, shop) -> None:
    decking = Category.objects.create(name="Decking", slug="decking")
    manager_page.goto(f"/manage/category/{decking.id}/data")

    expect(manager_page.locator("#site-actions").get_by_role("button", name="Actions")).to_be_hidden()
    add = manager_page.get_by_role("button", name="Add Top Category").bounding_box()
    delete = manager_page.get_by_role("button", name="Delete Category").bounding_box()
    view = manager_page.get_by_role("link", name="View in shop").bounding_box()
    assert add["y"] == delete["y"] == view["y"]
    assert add["x"] < delete["x"] < view["x"]
