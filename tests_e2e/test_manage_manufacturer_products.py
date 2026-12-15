"""The Products tab of a manufacturer: products are dragged from the products on the left into the products of the
manufacturer on the right and back, as on the Products tab of a category (test_manage_category_products.py), and
saved with the save pill. A product of another manufacturer shows it on the left and moves here on saving, after the
manager confirmed the move in a modal."""

from playwright.sync_api import Locator, Page, expect

from lfs.catalog.models import Product
from lfs.manufacturer.models import Manufacturer
from tests_e2e.test_manage_product_lists import drag, names_shown, row, save


def manufacturer(name: str) -> Manufacturer:
    return Manufacturer.objects.create(name=name, slug=name.lower().replace(" ", "-"))


def product(name: str, maker: Manufacturer | None = None) -> Product:
    return Product.objects.create(name=name, slug=name.lower(), active=True, manufacturer=maker)


def tab(maker: Manufacturer) -> str:
    return f"/manage/manufacturer/{maker.id}/products/"


def products(page: Page) -> Locator:
    return page.locator("#products-table")


def picks(page: Page) -> Locator:
    return page.locator("#sortable-table")


def stored(maker: Manufacturer | None) -> list[str]:
    return sorted(Product.objects.filter(manufacturer=maker).values_list("name", flat=True))


def test_a_product_of_another_manufacturer_dragged_in_moves_here_after_confirming(manager_page: Page, shop) -> None:
    acme, other = manufacturer("Acme"), manufacturer("Other Works")
    product("Lamp", acme)
    product("Apple", other)
    product("Table", other)
    product("Pear")
    manager_page.goto(tab(acme))
    expect(row(products(manager_page), "Apple")).to_contain_text("Other Works")

    drag(manager_page, row(products(manager_page), "Apple"), row(picks(manager_page), "Lamp"))
    drag(manager_page, row(products(manager_page), "Pear"), row(picks(manager_page), "Lamp"))
    expect(row(picks(manager_page), "Apple").get_by_text("New")).to_be_visible()

    dialog = manager_page.locator("#lfs-modal-lg")
    manager_page.locator(".lfs-action-bar").get_by_role("button", name="Save").click()
    expect(dialog.get_by_text("Products change their manufacturer")).to_be_visible()
    expect(dialog.get_by_role("listitem")).to_have_text(["Apple – Other Works"])
    dialog.get_by_role("button", name="Cancel").click()
    expect(dialog).to_be_hidden()
    assert stored(acme) == ["Lamp"]
    expect(row(picks(manager_page), "Apple").get_by_text("New")).to_be_visible()

    manager_page.locator(".lfs-action-bar").get_by_role("button", name="Save").click()
    with manager_page.expect_navigation():
        dialog.get_by_role("button", name="Save and move").click()
    assert stored(acme) == ["Apple", "Lamp", "Pear"]
    assert stored(other) == ["Table"]


def test_products_without_manufacturer_are_saved_without_asking(manager_page: Page, shop) -> None:
    acme = manufacturer("Acme")
    product("Lamp", acme)
    product("Apple")
    manager_page.goto(tab(acme))

    drag(manager_page, row(products(manager_page), "Apple"), row(picks(manager_page), "Lamp"))
    save(manager_page)

    assert stored(acme) == ["Apple", "Lamp"]
    expect(manager_page.locator("#lfs-modal-lg")).to_be_hidden()


def test_a_product_dragged_out_is_left_without_manufacturer(manager_page: Page, shop) -> None:
    acme = manufacturer("Acme")
    product("Lamp", acme)
    product("Table", acme)
    product("Apple")
    manager_page.goto(tab(acme))

    drag(manager_page, row(picks(manager_page), "Lamp"), row(products(manager_page), "Apple"))
    save(manager_page)

    assert stored(acme) == ["Table"]
    assert stored(None) == ["Apple", "Lamp"]


def test_a_product_dragged_out_and_cancelled_stays(manager_page: Page, shop) -> None:
    acme = manufacturer("Acme")
    product("Lamp", acme)
    product("Table", acme)
    product("Apple")
    manager_page.goto(tab(acme))

    drag(manager_page, row(picks(manager_page), "Lamp"), row(products(manager_page), "Apple"))
    expect(row(products(manager_page), "Lamp").get_by_text("Will be removed")).to_be_visible()
    with manager_page.expect_navigation():
        manager_page.get_by_role("link", name="Cancel").click()

    assert stored(acme) == ["Lamp", "Table"]
    assert names_shown(picks(manager_page)) == ["Lamp", "Table"]
    expect(manager_page.locator(".lfs-action-bar")).to_be_hidden()
