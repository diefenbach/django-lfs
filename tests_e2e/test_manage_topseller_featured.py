"""The topseller and featured pages: adding or removing products updates both lists at once, the products on the
left and the chosen ones on the right, and keeps the search of the products list."""

import pytest
from django.urls import reverse
from playwright.sync_api import Page, expect

from lfs.catalog.models import Product

PAGES = {
    "topseller": ("lfs_manage_topseller", "Add to Topseller", "Remove from Topseller", "#topseller-list"),
    "featured": ("lfs_manage_featured", "Add to Featured Products", "Remove from Featured", "#featured-list"),
}


@pytest.fixture
def products(shop) -> list[Product]:
    """Two roses and a lamp, so a search for "Rose" leaves the lamp out."""
    return [
        Product.objects.create(name=name, slug=name.lower().replace(" ", "-"), active=True)
        for name in ("Rose Red", "Rose White", "Lamp")
    ]


@pytest.mark.parametrize("page_name", PAGES)
def test_adding_and_removing_updates_both_lists(manager_page: Page, products, page_name: str) -> None:
    url, add, remove, chosen_id = PAGES[page_name]
    manager_page.goto(reverse(url))
    left = manager_page.locator("#products-list")
    right = manager_page.locator(chosen_id)

    left.get_by_role("row", name="Rose Red").get_by_role("checkbox").check()
    left.get_by_role("button", name=add).click()

    expect(right.get_by_role("link", name="Rose Red")).to_be_visible()
    expect(left.get_by_role("link", name="Rose Red")).to_have_count(0)

    right.get_by_role("row", name="Rose Red").get_by_role("checkbox").check()
    right.get_by_role("button", name=remove).click()

    expect(left.get_by_role("link", name="Rose Red")).to_be_visible()
    expect(right.get_by_role("link", name="Rose Red")).to_have_count(0)


@pytest.mark.parametrize("page_name", PAGES)
def test_adding_keeps_the_search_of_the_products_list(manager_page: Page, products, page_name: str) -> None:
    url, add, _remove, chosen_id = PAGES[page_name]
    manager_page.goto(reverse(url))
    left = manager_page.locator("#products-list")
    manager_page.locator("#product-search").fill("Rose")
    expect(left.get_by_role("link", name="Lamp")).to_have_count(0)

    left.get_by_role("row", name="Rose Red").get_by_role("checkbox").check()
    left.get_by_role("button", name=add).click()

    expect(manager_page.locator(chosen_id).get_by_role("link", name="Rose Red")).to_be_visible()
    expect(left.get_by_role("link", name="Rose White")).to_be_visible()
    expect(left.get_by_role("link", name="Lamp")).to_have_count(0)
