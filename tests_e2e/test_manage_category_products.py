"""The Products tab of a category: products are dragged from the products on the left into the products of the
category on the right and back, as on the other pages that pick products (test_manage_product_lists.py), and saved
with the save pill. The products of the category are a set that loads page by page and can be searched, so the save
pill sends only the products added and removed."""

from playwright.sync_api import Locator, Page, expect

from lfs.catalog.models import Category
from lfs.manage.product_lists import PAGE_SIZE
from tests_e2e.test_manage_product_lists import drag, names_shown, product, row, save


def lights() -> Category:
    return Category.objects.create(name="Lights", slug="lights")


def tab(category: Category) -> str:
    return f"/manage/category/{category.id}/products/"


def products(page: Page) -> Locator:
    return page.locator("#products-table")


def picks(page: Page) -> Locator:
    return page.locator("#sortable-table")


def stored(category: Category) -> list[str]:
    return sorted(category.products.values_list("name", flat=True))


def test_a_product_dragged_into_the_category_is_added_with_the_save_pill(manager_page: Page, shop) -> None:
    category = lights()
    category.products.add(product("Lamp"))
    product("Apple")
    manager_page.goto(tab(category))

    drag(manager_page, row(products(manager_page), "Apple"), row(picks(manager_page), "Lamp"))

    assert names_shown(picks(manager_page)) == ["Apple", "Lamp"]
    expect(row(picks(manager_page), "Apple").get_by_text("New")).to_be_visible()
    assert stored(category) == ["Lamp"]
    save(manager_page)
    assert stored(category) == ["Apple", "Lamp"]
    expect(row(picks(manager_page), "Apple")).to_be_visible()


def test_a_product_dragged_out_and_cancelled_stays_in_the_category(manager_page: Page, shop) -> None:
    category = lights()
    category.products.add(product("Lamp"), product("Table"))
    product("Apple")
    manager_page.goto(tab(category))

    drag(manager_page, row(picks(manager_page), "Lamp"), row(products(manager_page), "Apple"))
    expect(row(products(manager_page), "Lamp").get_by_text("Will be removed")).to_be_visible()
    with manager_page.expect_navigation():
        manager_page.get_by_role("link", name="Cancel").click()

    assert stored(category) == ["Lamp", "Table"]
    assert names_shown(picks(manager_page)) == ["Lamp", "Table"]
    expect(manager_page.locator(".lfs-action-bar")).to_be_hidden()


def test_a_category_with_more_products_than_shown_keeps_those_not_loaded(manager_page: Page, shop) -> None:
    """The products of the category load while scrolling; loading more is no change, and saving keeps the products
    that were never loaded."""
    category = lights()
    category.products.add(*(product(f"Lamp {i:02}") for i in range(PAGE_SIZE + 5)))
    product("Apple")
    manager_page.goto(tab(category))
    pill = manager_page.locator(".lfs-action-bar")
    expect(picks(manager_page).locator("tr[data-id]")).to_have_count(PAGE_SIZE)

    row(picks(manager_page), f"Lamp {PAGE_SIZE - 1}").scroll_into_view_if_needed()
    expect(picks(manager_page).locator("tr[data-id]")).to_have_count(PAGE_SIZE + 5)
    expect(pill).to_be_hidden()

    manager_page.goto(tab(category))
    drag(manager_page, row(picks(manager_page), "Lamp 00"), row(products(manager_page), "Apple"))
    expect(pill).to_be_visible()
    save(manager_page)

    assert stored(category) == [f"Lamp {i:02}" for i in range(1, PAGE_SIZE + 5)]


def test_searching_the_category_keeps_the_products_moved(manager_page: Page, shop) -> None:
    category = lights()
    category.products.add(product("Lamp"), product("Table"), product("Desk"))
    product("Apple"), product("Cherry")
    manager_page.goto(tab(category))

    drag(manager_page, row(products(manager_page), "Apple"), row(picks(manager_page), "Lamp"))
    drag(manager_page, row(picks(manager_page), "Table"), row(products(manager_page), "Cherry"))
    manager_page.locator("#picked-products-search").fill("l")

    # Desk is not found; Table is, but it stays out; Apple, added, stays on top.
    expect(row(picks(manager_page), "Desk")).to_have_count(0)
    assert names_shown(picks(manager_page)) == ["Apple", "Lamp"]
    expect(row(products(manager_page), "Table").get_by_text("Will be removed")).to_be_visible()
    save(manager_page)
    assert stored(category) == ["Apple", "Desk", "Lamp"]


def test_the_help_of_the_category_products_shows_on_hover(manager_page: Page, shop) -> None:
    manager_page.goto(tab(lights()))

    manager_page.locator("#picked-products [data-bs-toggle=popover]").hover()

    expect(manager_page.locator(".popover")).to_contain_text("The shop sorts them")
