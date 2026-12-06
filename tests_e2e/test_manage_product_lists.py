"""A shop manager picks topsellers and featured products by drag and drop: rows are selected like in a file manager
(click, Ctrl/Cmd+click, Shift+click) and the selected rows are dragged together from the products into the list, out
of it again, or within it to sort them. Both pages share this behaviour, so every test runs on both."""

import re
from dataclasses import dataclass

import pytest
from playwright.sync_api import Locator, Page, expect

from lfs.catalog.models import Product
from lfs.marketing.models import FeaturedProduct, Topseller

SELECTED = re.compile(r"\btable-primary\b")


@dataclass
class ListPage:
    """One of the two management pages with the products on the left and the picked products on the right."""

    url: str
    model: type[Topseller] | type[FeaturedProduct]


@pytest.fixture(
    params=[ListPage("/manage/topsellers", Topseller), ListPage("/manage/featured", FeaturedProduct)],
    ids=["topsellers", "featured"],
)
def list_page(request: pytest.FixtureRequest, shop) -> ListPage:
    return request.param


def product(name: str) -> Product:
    return Product.objects.create(name=name, slug=name.lower(), active=True)


def picked(list_page: ListPage, *names: str) -> None:
    """Put new products with the given names into the page's list, in this order."""
    for index, name in enumerate(names):
        list_page.model.objects.create(product=product(name), position=(index + 1) * 10)


def stored(list_page: ListPage) -> list[str]:
    """The names of the products in the page's list as stored, in their order."""
    return list(list_page.model.objects.order_by("position").values_list("product__name", flat=True))


def products(page: Page) -> Locator:
    return page.locator("#products-table")


def picks(page: Page) -> Locator:
    return page.locator("#sortable-table")


def row(table: Locator, name: str) -> Locator:
    return table.locator("tr").filter(has_text=name)


def click_row(page: Page, table: Locator, name: str, modifiers: list | None = None) -> None:
    """Click a row in its SKU cell, away from the product link."""
    row(table, name).locator("td").nth(-2).click(modifiers=modifiers or [])


def drag(page: Page, source: Locator, target: Locator, url: str, below: bool = True) -> None:
    """Drag a row onto the lower (or upper) edge of a target and wait for the change to be saved.

    The mouse moves in steps: SortableJS only moves rows when it sees the pointer pass over them. At the target it
    waits for the rows' animation and moves once more, as SortableJS ignores rows that are still moving.
    """
    start = source.bounding_box()
    end = target.bounding_box()
    assert start is not None and end is not None
    with page.expect_response(re.compile(url)) as response:
        page.mouse.move(start["x"] + start["width"] / 2, start["y"] + start["height"] / 2)
        page.mouse.down()
        x, y = end["x"] + end["width"] / 2, end["y"] + end["height"] - 3 if below else end["y"] + 3
        page.mouse.move(x, y, steps=20)
        page.wait_for_timeout(200)
        page.mouse.move(x + 1, y, steps=2)
        page.mouse.up()
    assert response.value.status < 400


def test_rows_are_selected_by_click_ctrl_click_and_shift_click(manager_page: Page, list_page: ListPage) -> None:
    for name in ("Apple", "Banana", "Cherry", "Date"):
        product(name)
    manager_page.goto(list_page.url)
    table = products(manager_page)

    click_row(manager_page, table, "Banana")
    click_row(manager_page, table, "Date", ["ControlOrMeta"])
    expect(table.locator("tr.table-primary")).to_have_count(2)

    click_row(manager_page, table, "Apple")
    click_row(manager_page, table, "Cherry", ["Shift"])
    for name in ("Apple", "Banana", "Cherry"):
        expect(row(table, name)).to_have_class(SELECTED)
    expect(row(table, "Date")).not_to_have_class(SELECTED)

    click_row(manager_page, table, "Banana", ["ControlOrMeta"])
    click_row(manager_page, table, "Date")
    expect(table.locator("tr.table-primary")).to_have_count(1)
    expect(row(table, "Date")).to_have_class(SELECTED)


def test_dragging_selected_products_into_the_list_adds_them_at_the_drop_position(
    manager_page: Page, list_page: ListPage
) -> None:
    picked(list_page, "Lamp", "Table")
    for name in ("Apple", "Banana", "Cherry"):
        product(name)
    manager_page.goto(list_page.url)

    click_row(manager_page, products(manager_page), "Apple")
    click_row(manager_page, products(manager_page), "Cherry", ["ControlOrMeta"])
    drag(manager_page, row(products(manager_page), "Apple"), row(picks(manager_page), "Lamp"), "/add")

    expect(row(picks(manager_page), "Cherry")).to_be_visible()
    expect(row(products(manager_page), "Apple")).to_have_count(0)
    expect(row(products(manager_page), "Banana")).to_be_visible()
    assert stored(list_page) == ["Lamp", "Apple", "Cherry", "Table"]


def test_dragging_a_product_into_the_empty_list_adds_it(manager_page: Page, list_page: ListPage) -> None:
    product("Apple")
    manager_page.goto(list_page.url)

    drag(manager_page, row(products(manager_page), "Apple"), picks(manager_page), "/add")

    expect(row(picks(manager_page), "Apple")).to_be_visible()
    assert stored(list_page) == ["Apple"]


def test_dragging_selected_entries_to_the_products_removes_them(manager_page: Page, list_page: ListPage) -> None:
    picked(list_page, "Lamp", "Chair", "Sofa", "Table")
    product("Apple")
    manager_page.goto(list_page.url)

    click_row(manager_page, picks(manager_page), "Chair")
    click_row(manager_page, picks(manager_page), "Sofa", ["Shift"])
    drag(manager_page, row(picks(manager_page), "Chair"), row(products(manager_page), "Apple"), "/update")

    expect(row(products(manager_page), "Sofa")).to_be_visible()
    expect(row(picks(manager_page), "Chair")).to_have_count(0)
    assert stored(list_page) == ["Lamp", "Table"]


def test_dragging_selected_entries_within_the_list_sorts_them(manager_page: Page, list_page: ListPage) -> None:
    picked(list_page, "Lamp", "Chair", "Sofa", "Table")
    manager_page.goto(list_page.url)

    click_row(manager_page, picks(manager_page), "Sofa")
    click_row(manager_page, picks(manager_page), "Table", ["Shift"])
    drag(manager_page, row(picks(manager_page), "Table"), row(picks(manager_page), "Lamp"), "/sort", below=False)

    assert stored(list_page) == ["Sofa", "Table", "Lamp", "Chair"]


def test_checked_products_are_still_added_with_the_button(manager_page: Page, list_page: ListPage) -> None:
    product("Apple")
    product("Banana")
    manager_page.goto(list_page.url)

    row(products(manager_page), "Banana").get_by_role("checkbox").check()
    manager_page.get_by_role("button", name=re.compile("Add to")).click()

    expect(row(picks(manager_page), "Banana")).to_be_visible()
    expect(row(products(manager_page), "Banana")).to_have_count(0)
    assert stored(list_page) == ["Banana"]
