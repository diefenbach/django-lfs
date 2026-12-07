"""What the accessories and related products tabs of a product add to dragging products into a list
(test_manage_product_lists.py): related products are a set that is not sorted by hand, each accessory has a
quantity, and a variant's switch for its own list is saved with the save pill."""

import re

from playwright.sync_api import Locator, Page, expect

from lfs.catalog.models import Product, ProductAccessories
from lfs.catalog.settings import VARIANT
from tests_e2e.test_manage_product_lists import click_row, drag, drop_at, move_to, names_shown, product, row, save

DROP_TARGET = re.compile(r"\bdrop-target\b")


def host(**kwargs: object) -> Product:
    return Product.objects.create(name="Host", slug="host", active=True, **kwargs)


def products(page: Page) -> Locator:
    return page.locator("#products-table")


def picks(page: Page) -> Locator:
    return page.locator("#sortable-table")


def related(product: Product) -> list[str]:
    return sorted(product.related_products.values_list("name", flat=True))


def test_products_dropped_in_the_related_products_go_on_top_of_them(manager_page: Page, shop) -> None:
    """Related products are not sorted by hand: while dragging, the card is marked instead of showing a place."""
    shown = host()
    shown.related_products.add(product("Lamp"), product("Table"))
    product("Apple")
    product("Cherry")
    manager_page.goto(f"/manage/product/{shown.id}/related/")
    card = manager_page.locator("#picked-products")

    click_row(manager_page, products(manager_page), "Apple")
    click_row(manager_page, products(manager_page), "Cherry", ["ControlOrMeta"])
    box = row(picks(manager_page), "Table").bounding_box()
    assert box is not None
    move_to(manager_page, row(products(manager_page), "Apple"), box["x"] + 50, box["y"] + box["height"] - 3)
    expect(card).to_have_class(DROP_TARGET)
    expect(picks(manager_page).locator("tr", has_text="Apple")).to_be_hidden()
    manager_page.mouse.up()

    expect(card).not_to_have_class(DROP_TARGET)
    assert names_shown(picks(manager_page)) == ["Apple", "Cherry", "Lamp", "Table"]
    expect(row(picks(manager_page), "Apple").get_by_text("New")).to_be_visible()
    save(manager_page)
    assert related(shown) == ["Apple", "Cherry", "Lamp", "Table"]


def test_related_products_dragged_out_are_removed(manager_page: Page, shop) -> None:
    shown = host()
    shown.related_products.add(product("Lamp"), product("Table"))
    product("Apple")
    manager_page.goto(f"/manage/product/{shown.id}/related/")

    drag(manager_page, row(picks(manager_page), "Lamp"), row(products(manager_page), "Apple"))

    assert names_shown(products(manager_page)) == ["Lamp", "Apple"]
    save(manager_page)
    assert related(shown) == ["Table"]


def test_related_products_cannot_be_sorted(manager_page: Page, shop) -> None:
    shown = host()
    shown.related_products.add(product("Lamp"), product("Table"))
    manager_page.goto(f"/manage/product/{shown.id}/related/")

    drag(manager_page, row(picks(manager_page), "Table"), row(picks(manager_page), "Lamp"), below=False)

    assert names_shown(picks(manager_page)) == ["Lamp", "Table"]
    expect(manager_page.locator(".lfs-action-bar")).to_be_hidden()


def quantities(product: Product) -> list[tuple[str, float]]:
    return list(
        ProductAccessories.objects.filter(product=product)
        .order_by("position")
        .values_list("accessory__name", "quantity")
    )


def quantity(page: Page, name: str) -> Locator:
    return row(picks(page), name).get_by_label("Quantity")


def test_the_quantities_of_accessories_are_saved_with_the_list(manager_page: Page, shop) -> None:
    shown = host()
    ProductAccessories.objects.create(product=shown, accessory=product("Lamp"), position=10, quantity=2)
    product("Apple")
    manager_page.goto(f"/manage/product/{shown.id}/accessories/")
    expect(row(products(manager_page), "Apple").get_by_label("Quantity")).to_be_hidden()

    drag(manager_page, row(products(manager_page), "Apple"), row(picks(manager_page), "Lamp"))
    expect(quantity(manager_page, "Apple")).to_have_value("1")
    quantity(manager_page, "Lamp").fill("0.5")

    expect(row(picks(manager_page), "Lamp")).not_to_have_class(re.compile(r"\btable-primary\b"))
    save(manager_page)
    assert quantities(shown) == [("Lamp", 0.5), ("Apple", 1.0)]


def test_changing_a_quantity_shows_the_save_pill(manager_page: Page, shop) -> None:
    shown = host()
    ProductAccessories.objects.create(product=shown, accessory=product("Lamp"), position=10, quantity=1)
    manager_page.goto(f"/manage/product/{shown.id}/accessories/")
    pill = manager_page.locator(".lfs-action-bar")
    expect(pill).to_be_hidden()

    quantity(manager_page, "Lamp").fill("3")

    expect(pill).to_be_visible()
    save(manager_page)
    assert quantities(shown) == [("Lamp", 3.0)]


def test_an_accessory_dragged_out_is_removed_whatever_its_quantity(manager_page: Page, shop) -> None:
    """The quantity of a row taken out of the list is not sent, so it cannot stop the list from being saved."""
    shown = host()
    for position, name in enumerate(["Lamp", "Table"]):
        ProductAccessories.objects.create(product=shown, accessory=product(name), position=position)
    manager_page.goto(f"/manage/product/{shown.id}/accessories/")

    quantity(manager_page, "Lamp").fill("")
    card = manager_page.locator("#offered-products").bounding_box()
    assert card is not None
    drop_at(
        manager_page, row(picks(manager_page), "Lamp"), card["x"] + card["width"] / 2, card["y"] + card["height"] / 2
    )
    expect(row(products(manager_page), "Lamp")).to_be_visible()
    save(manager_page)

    assert quantities(shown) == [("Table", 1.0)]


def test_a_variants_switch_for_its_own_accessories_is_saved_with_the_save_pill(manager_page: Page, shop) -> None:
    variant = Product.objects.create(name="Red", slug="red", active=True, sub_type=VARIANT, parent=host())
    manager_page.goto(f"/manage/product/{variant.id}/accessories/")
    pill = manager_page.locator(".lfs-action-bar")

    manager_page.get_by_label("Active accessories").check()

    expect(pill).to_be_visible()
    save(manager_page)
    variant.refresh_from_db()
    assert variant.active_accessories is True
    expect(manager_page.get_by_label("Active accessories")).to_be_checked()
