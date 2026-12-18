"""A shop manager picks topsellers, featured products and a product's accessories by drag and drop: rows are selected
like in a file manager (click, Ctrl/Cmd+click, Shift+click) and the selected rows are dragged together from the
products into the list, out of it again, or within it to sort them. Nothing is stored before the save pill's Save.
The pages share this behaviour, so every test runs on each. Related products, which are not sorted, and what only
accessories have are tested in test_manage_product_list_tabs.py."""

import re
from collections.abc import Callable
from dataclasses import dataclass

import pytest
from playwright.sync_api import Locator, Page, expect

from lfs.catalog.models import Category, Product
from lfs.catalog.settings import PRODUCT_WITH_VARIANTS, VARIANT
from lfs.marketing.models import FeaturedProduct, Topseller

SELECTED = re.compile(r"\btable-primary\b")


@dataclass
class ListPage:
    """One of the management pages with the products on the left and the picked products on the right, in order."""

    url: str
    pick: Callable[[Product, int], object]
    """Store a product in the list at a position."""
    stored: Callable[[], list[str]]
    """The names of the products in the list as stored, in their order."""


def marketing_list(url: str, model: type[Topseller] | type[FeaturedProduct]) -> ListPage:
    return ListPage(
        url,
        lambda product, position: model.objects.create(product=product, position=position),
        lambda: list(model.objects.order_by("position").values_list("product__name", flat=True)),
    )


def accessories_tab() -> ListPage:
    """The accessories tab of a product, which the other products can be picked for."""
    host = Product.objects.create(name="Host", slug="host", active=True)
    entries = host.productaccessories_product
    return ListPage(
        f"/manage/product/{host.id}/accessories/",
        lambda product, position: entries.create(accessory=product, position=position),
        lambda: list(entries.order_by("position").values_list("accessory__name", flat=True)),
    )


@pytest.fixture(params=["topsellers", "featured", "accessories"])
def list_page(request: pytest.FixtureRequest, shop) -> ListPage:
    if request.param == "accessories":
        return accessories_tab()
    model = Topseller if request.param == "topsellers" else FeaturedProduct
    return marketing_list(f"/manage/{request.param}", model)


def product(name: str) -> Product:
    return Product.objects.create(name=name, slug=name.lower(), active=True)


def picked(list_page: ListPage, *names: str) -> None:
    """Put new products with the given names into the page's list, in this order."""
    for index, name in enumerate(names):
        list_page.pick(product(name), (index + 1) * 10)


def stored(list_page: ListPage) -> list[str]:
    """The names of the products in the page's list as stored, in their order."""
    return list_page.stored()


def search(page: Page) -> Locator:
    """The search of the products (the product pages have another one, of the products in their sidebar)."""
    return page.locator("#product-filters").get_by_role("searchbox")


def products(page: Page) -> Locator:
    return page.locator("#products-table")


def picks(page: Page) -> Locator:
    return page.locator("#sortable-table")


def row(table: Locator, name: str) -> Locator:
    return table.locator("tr").filter(has_text=name)


def click_row(page: Page, table: Locator, name: str, modifiers: list | None = None) -> None:
    """Click a row in its SKU cell, away from the product link."""
    row(table, name).locator("td").nth(-2).click(modifiers=modifiers or [])


# SortableJS lets moved rows slide into their new place (``animation`` in product-lists.js) and marks them with the
# property ``animated`` meanwhile.
ROWS_STAND_STILL = (
    "() => ![...document.querySelectorAll('#products-table tr, #sortable-table tr')].some(row => row.animated)"
)


def move_to(page: Page, source: Locator, x: float, y: float) -> None:
    """Press the mouse on a row and move it to a point, without dropping.

    The mouse moves in steps: SortableJS only moves rows when it sees the pointer pass over them. It starts the drag
    a tick after the browser's dragstart and ignores the pointer until then; on a slow runner all steps could pass
    before that and the row stayed where it was, so the steps start once the row shows that it is dragged. At the
    point it waits until the rows stand still and moves once more, as SortableJS ignores the pointer over rows that
    are still moving. A fixed wait for the animation (150 ms) was not enough on a slow runner, where its end comes
    late: the row then stayed where SortableJS had put it on the way, above its target or outside the list.
    """
    start = source.bounding_box()
    assert start is not None
    product_id = source.get_attribute("data-id")
    x0, y0 = start["x"] + start["width"] / 2, start["y"] + start["height"] / 2
    page.mouse.move(x0, y0)
    page.mouse.down()
    page.mouse.move(x0 + 10, y0)
    # The row itself; dragged without the browser's drag and drop, SortableJS shows a copy of it under the pointer.
    expect(page.locator(f'tr[data-id="{product_id}"].sortable-ghost')).to_have_count(1)
    page.mouse.move(x, y, steps=20)
    page.wait_for_function(ROWS_STAND_STILL)
    page.mouse.move(x + 1, y, steps=2)


def drop_at(page: Page, source: Locator, x: float, y: float) -> None:
    """Drag a row to a point and drop it there."""
    move_to(page, source, x, y)
    page.mouse.up()


# Whether the dragged row stands on the wanted side of the target row in a sorted list; a target that is a list, or a
# row of a list that is not sorted (the products), takes the row anywhere.
IN_PLACE = """([row, target, below]) => {
    if (target.tagName !== 'TR' || target.parentNode.hasAttribute('data-unordered')) return true;
    if (row.parentNode !== target.parentNode) return false;
    return Boolean(target.compareDocumentPosition(row) & Node.DOCUMENT_POSITION_FOLLOWING) === below;
}"""


def drag(page: Page, source: Locator, target: Locator, below: bool = True) -> None:
    """Drag a row onto the lower (or upper) edge of a target row and drop it there.

    Like a hand watching the list, it moves to the target's edge again until the row stands below (or above) it:
    the first place SortableJS gives a row coming from the other list depends on where the pointer enters the target
    (from above it goes above), and the target then slides away from under the pointer. On a slow runner the pointer
    sometimes entered the target first in its upper half, and the row was dropped above it.
    """
    end = target.bounding_box()
    assert end is not None
    row, aim = source.element_handle(), target.element_handle()
    move_to(page, source, end["x"] + end["width"] / 2, end["y"] + end["height"] - 3 if below else end["y"] + 3)
    for _ in range(5):
        if page.evaluate(IN_PLACE, [row, aim, below]):
            break
        box = target.bounding_box()
        assert box is not None
        page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] - 3 if below else box["y"] + 3, steps=5)
        page.wait_for_function(ROWS_STAND_STILL)
    page.mouse.up()


def save(page: Page) -> None:
    """Save with the save pill and wait for the page it loads."""
    with page.expect_navigation():
        page.get_by_role("button", name="Save").click()


def below_last_row(table: Locator) -> tuple[float, float]:
    """A point in the empty space of a list, well below its last row."""
    last = table.locator("tr[data-id]").last.bounding_box()
    assert last is not None
    return last["x"] + last["width"] / 2, last["y"] + last["height"] + 60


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

    click_row(manager_page, products(manager_page), "Cherry")
    click_row(manager_page, products(manager_page), "Apple", ["ControlOrMeta"])  # in the order of the products
    drag(manager_page, row(products(manager_page), "Apple"), row(picks(manager_page), "Lamp"))

    expect(row(picks(manager_page), "Cherry")).to_be_visible()
    expect(row(products(manager_page), "Apple")).to_have_count(0)
    expect(row(products(manager_page), "Banana")).to_be_visible()
    save(manager_page)
    assert stored(list_page) == ["Lamp", "Apple", "Cherry", "Table"]


def test_dragging_a_product_into_the_empty_list_adds_it(manager_page: Page, list_page: ListPage) -> None:
    """The empty list shows no hint, only the space to drop products on."""
    product("Apple")
    manager_page.goto(list_page.url)
    expect(picks(manager_page).locator("tr:not(.drop-space)")).to_have_count(0)
    expect(picks(manager_page).locator("tr.drop-space")).to_be_visible()

    drag(manager_page, row(products(manager_page), "Apple"), picks(manager_page))

    expect(row(picks(manager_page), "Apple")).to_be_visible()
    save(manager_page)
    assert stored(list_page) == ["Apple"]


def test_dragging_selected_entries_to_the_products_removes_them(manager_page: Page, list_page: ListPage) -> None:
    picked(list_page, "Lamp", "Chair", "Sofa", "Table")
    product("Apple")
    manager_page.goto(list_page.url)

    click_row(manager_page, picks(manager_page), "Chair")
    click_row(manager_page, picks(manager_page), "Sofa", ["Shift"])
    drag(manager_page, row(picks(manager_page), "Chair"), row(products(manager_page), "Apple"))

    expect(row(products(manager_page), "Sofa")).to_be_visible()
    expect(row(picks(manager_page), "Chair")).to_have_count(0)
    save(manager_page)
    assert stored(list_page) == ["Lamp", "Table"]


def test_entries_dragged_to_the_products_go_to_their_top(manager_page: Page, list_page: ListPage) -> None:
    """Wherever they are dropped among the products, which are not sorted by hand, so they cannot get lost there."""
    picked(list_page, "Lamp", "Chair", "Table")
    for name in ("Apple", "Banana", "Cherry"):
        product(name)
    manager_page.goto(list_page.url)

    click_row(manager_page, picks(manager_page), "Table")
    click_row(manager_page, picks(manager_page), "Lamp", ["ControlOrMeta"])
    drag(manager_page, row(picks(manager_page), "Table"), row(products(manager_page), "Cherry"))

    assert names_shown(products(manager_page)) == ["Lamp", "Table", "Apple", "Banana", "Cherry"]
    save(manager_page)
    assert stored(list_page) == ["Chair"]


def test_dragging_over_the_products_marks_them_instead_of_showing_where_a_row_would_go(
    manager_page: Page, list_page: ListPage
) -> None:
    picked(list_page, "Lamp")
    for name in ("Apple", "Banana"):
        product(name)
    manager_page.goto(list_page.url)
    card = manager_page.locator("#offered-products")

    box = row(products(manager_page), "Apple").bounding_box()
    assert box is not None
    move_to(manager_page, row(picks(manager_page), "Lamp"), box["x"] + 50, box["y"] + box["height"] - 3)

    expect(card).to_have_class(re.compile(r"\bdrop-target\b"))
    expect(products(manager_page).locator("tr", has_text="Lamp")).to_be_hidden()
    manager_page.mouse.up()
    expect(card).not_to_have_class(re.compile(r"\bdrop-target\b"))


def swap_in_something_else(page: Page) -> None:
    """Lets htmx swap the images of the image browser into its closed dialog, elsewhere on the page, and waits until
    htmx has settled them."""
    page.evaluate(
        """() => new Promise((resolve) => {
            document.addEventListener('htmx:afterSettle', resolve, {once: true});
            htmx.ajax('GET', '/manage/tinymce/image-browser/', '#imageContainer');
        })"""
    )


def test_a_drag_goes_on_while_the_page_swaps_in_something_else(manager_page: Page, list_page: ListPage) -> None:
    """Each swap of htmx, also one elsewhere on the page, set the lists up anew, which broke off a drag going on: the
    dropped row stood in the list, but was neither marked nor saved."""
    picked(list_page, "Lamp")
    product("Apple")
    manager_page.goto(list_page.url)

    box = row(picks(manager_page), "Lamp").bounding_box()
    assert box is not None
    move_to(manager_page, row(products(manager_page), "Apple"), box["x"] + 50, box["y"] + box["height"] - 3)
    swap_in_something_else(manager_page)
    manager_page.mouse.up()

    expect(row(picks(manager_page), "Apple").get_by_text("New")).to_be_visible()
    expect(manager_page.locator(".lfs-action-bar")).to_be_visible()
    save(manager_page)
    assert stored(list_page) == ["Lamp", "Apple"]


INDENTED = re.compile(r"\bindented\b")


def variants(parent: str, *names: str) -> Product:
    """A product with variants of their own names, in this order."""
    lamp = Product.objects.create(name=parent, slug=parent.lower(), active=True, sub_type=PRODUCT_WITH_VARIANTS)
    for position, name in enumerate(names):
        Product.objects.create(
            name=name,
            slug=name.lower().replace(" ", "-"),
            active=True,
            sub_type=VARIANT,
            parent=lamp,
            active_name=True,
            variant_position=position,
        )
    return lamp


def test_variants_are_indented_where_they_follow_their_parent(manager_page: Page, list_page: ListPage) -> None:
    variants("Light", "Lamp blue", "Lamp red", "Lamp green")
    variants("Sofa", "Sofa grey")
    product("Chair")
    for position, name in enumerate(["Light", "Lamp blue", "Chair", "Lamp red"]):
        list_page.pick(Product.objects.get(name=name), position)
    manager_page.goto(list_page.url)

    expect(row(picks(manager_page), "Lamp blue")).to_have_class(INDENTED)
    expect(row(picks(manager_page), "Lamp red")).not_to_have_class(INDENTED)
    expect(row(products(manager_page), "Sofa grey")).to_have_class(INDENTED)
    expect(row(products(manager_page), "Lamp green")).not_to_have_class(INDENTED)  # its parent is in the list

    drag(manager_page, row(picks(manager_page), "Lamp red"), row(picks(manager_page), "Lamp blue"))
    expect(row(picks(manager_page), "Lamp red")).to_have_class(INDENTED)
    drag(manager_page, row(picks(manager_page), "Light"), row(picks(manager_page), "Chair"))
    expect(row(picks(manager_page), "Lamp blue")).not_to_have_class(INDENTED)


def test_dragging_selected_entries_within_the_list_sorts_them(manager_page: Page, list_page: ListPage) -> None:
    picked(list_page, "Lamp", "Chair", "Sofa", "Table")
    manager_page.goto(list_page.url)

    click_row(manager_page, picks(manager_page), "Sofa")
    click_row(manager_page, picks(manager_page), "Table", ["Shift"])
    drag(manager_page, row(picks(manager_page), "Table"), row(picks(manager_page), "Lamp"), below=False)
    save(manager_page)
    assert stored(list_page) == ["Sofa", "Table", "Lamp", "Chair"]


def test_the_drag_image_shows_all_selected_rows(manager_page: Page, list_page: ListPage) -> None:
    for name in ("Apple", "Banana", "Cherry", "Date"):
        product(name)
    picked(list_page, "Lamp")
    manager_page.goto(list_page.url)

    click_row(manager_page, products(manager_page), "Apple")
    click_row(manager_page, products(manager_page), "Cherry", ["Shift"])
    target = row(picks(manager_page), "Lamp").bounding_box()
    assert target is not None
    move_to(manager_page, row(products(manager_page), "Banana"), target["x"] + 50, target["y"] + 5)

    image = manager_page.locator(".product-drag-image tr[data-id]")
    expect(image).to_have_count(3)
    assert [name.strip() for name in image.locator("a").all_inner_texts()] == ["Apple", "Banana", "Cherry"]
    manager_page.mouse.up()


def test_products_dropped_below_the_last_entry_are_added_at_the_end(manager_page: Page, list_page: ListPage) -> None:
    picked(list_page, "Lamp", "Table")
    product("Apple")
    manager_page.goto(list_page.url)

    drop_at(manager_page, row(products(manager_page), "Apple"), *below_last_row(picks(manager_page)))

    expect(row(picks(manager_page), "Apple")).to_be_visible()
    save(manager_page)
    assert stored(list_page) == ["Lamp", "Table", "Apple"]


def test_entries_dropped_below_the_last_entry_are_sorted_to_the_end(manager_page: Page, list_page: ListPage) -> None:
    picked(list_page, "Lamp", "Chair", "Table")
    manager_page.goto(list_page.url)

    drop_at(manager_page, row(picks(manager_page), "Lamp"), *below_last_row(picks(manager_page)))
    save(manager_page)
    assert stored(list_page) == ["Chair", "Table", "Lamp"]


@pytest.mark.parametrize("selection", [("Lamp", "Chair"), ("Lamp", "Chair", "Sofa")], ids=["two", "three"])
def test_entries_dropped_below_a_row_land_below_it(manager_page: Page, list_page: ListPage, selection: tuple) -> None:
    picked(list_page, "Lamp", "Chair", "Sofa", "Table")
    manager_page.goto(list_page.url)

    click_row(manager_page, picks(manager_page), "Lamp")
    click_row(manager_page, picks(manager_page), selection[-1], ["Shift"])
    drag(manager_page, row(picks(manager_page), "Chair"), row(picks(manager_page), "Table"))
    save(manager_page)

    rest = [name for name in ("Sofa",) if name not in selection]
    assert stored(list_page) == [*rest, "Table", *selection]


def test_a_click_on_the_name_selects_the_row_and_a_double_click_opens_the_product(
    manager_page: Page, list_page: ListPage
) -> None:
    apple = product("Apple")
    product("Banana")
    manager_page.goto(list_page.url)

    row(products(manager_page), "Apple").get_by_role("link", name="Apple").click()
    expect(row(products(manager_page), "Apple")).to_have_class(SELECTED)
    assert manager_page.url.endswith(list_page.url)

    row(products(manager_page), "Apple").get_by_role("link", name="Apple").dblclick()
    expect(manager_page).to_have_url(re.compile(f"/manage/product/{apple.id}/data/$"))


def test_a_drop_stores_nothing_until_saved_and_marks_the_changes(manager_page: Page, list_page: ListPage) -> None:
    picked(list_page, "Lamp", "Table")
    product("Apple")
    manager_page.goto(list_page.url)
    requests: list[str] = []
    manager_page.on("request", lambda r: requests.append(r.url))
    pill = manager_page.locator(".lfs-action-bar")
    expect(pill).to_be_hidden()

    drag(manager_page, row(products(manager_page), "Apple"), row(picks(manager_page), "Lamp"))
    drag(manager_page, row(picks(manager_page), "Table"), products(manager_page))

    expect(pill).to_be_visible()
    expect(row(picks(manager_page), "Apple").get_by_text("New")).to_be_visible()
    expect(row(picks(manager_page), "Lamp").get_by_text("New")).to_be_hidden()
    expect(row(products(manager_page), "Table").get_by_text("Will be removed")).to_be_visible()
    assert requests == []
    assert stored(list_page) == ["Lamp", "Table"]


def test_cancel_brings_back_the_stored_list(manager_page: Page, list_page: ListPage) -> None:
    picked(list_page, "Lamp", "Table")
    product("Apple")
    manager_page.goto(list_page.url)

    drag(manager_page, row(products(manager_page), "Apple"), row(picks(manager_page), "Lamp"))
    with manager_page.expect_navigation():
        manager_page.get_by_role("link", name="Cancel").click()

    assert names_shown(picks(manager_page)) == ["Lamp", "Table"]
    expect(manager_page.locator(".lfs-action-bar")).to_be_hidden()
    assert stored(list_page) == ["Lamp", "Table"]


def test_filtering_the_products_keeps_the_unsaved_changes(manager_page: Page, list_page: ListPage) -> None:
    """The products swapped in leave out the rows put into the list and show the rows taken out of it."""
    picked(list_page, "Lamp", "Table")
    product("Apple")
    product("Apricot")
    manager_page.goto(list_page.url)

    drag(manager_page, row(products(manager_page), "Apple"), row(picks(manager_page), "Lamp"))
    expect(row(picks(manager_page), "Apple")).to_have_count(1)
    drag(manager_page, row(picks(manager_page), "Table"), row(products(manager_page), "Apricot"))
    expect(row(products(manager_page), "Table")).to_have_count(1)
    with manager_page.expect_response(re.compile(r"filter=Ap")):
        search(manager_page).fill("Ap")
    manager_page.wait_for_load_state("networkidle")

    assert names_shown(products(manager_page)) == ["Table", "Apricot"]
    expect(row(products(manager_page), "Table").get_by_text("Will be removed")).to_be_visible()
    save(manager_page)
    assert stored(list_page) == ["Lamp", "Apple"]


def test_the_products_are_limited_to_active_ones_until_switched_off(manager_page: Page, list_page: ListPage) -> None:
    product("Apple")
    Product.objects.create(name="Apricot", slug="apricot", active=False)
    product("Cherry")
    manager_page.goto(list_page.url)
    expect(row(products(manager_page), "Apple")).to_be_visible()
    expect(row(products(manager_page), "Apricot")).to_have_count(0)

    search(manager_page).fill("Ap")
    expect(row(products(manager_page), "Cherry")).to_have_count(0)
    manager_page.get_by_label("Only active products").uncheck()
    expect(row(products(manager_page), "Apricot")).to_be_visible()
    expect(row(products(manager_page), "Cherry")).to_have_count(0)

    manager_page.reload()  # the address holds all filters
    expect(manager_page.get_by_label("Only active products")).not_to_be_checked()
    expect(search(manager_page)).to_have_value("Ap")
    expect(row(products(manager_page), "Apricot")).to_be_visible()
    expect(row(products(manager_page), "Cherry")).to_have_count(0)


def test_switching_only_active_back_on_hides_the_inactive_products_again(
    manager_page: Page, list_page: ListPage
) -> None:
    product("Apple")
    Product.objects.create(name="Apricot", slug="apricot", active=False)
    manager_page.goto(list_page.url)
    switch = manager_page.get_by_label("Only active products")
    switch.uncheck()
    expect(row(products(manager_page), "Apricot")).to_be_visible()

    switch.check()
    expect(row(products(manager_page), "Apricot")).to_have_count(0)
    expect(row(products(manager_page), "Apple")).to_be_visible()

    manager_page.reload()  # the address holds the switch
    expect(manager_page.get_by_label("Only active products")).to_be_checked()
    expect(row(products(manager_page), "Apricot")).to_have_count(0)


def test_the_products_load_their_next_rows_when_scrolled_to_the_end(manager_page: Page, list_page: ListPage) -> None:
    for i in range(60):
        product(f"Item {i:02}")
    manager_page.goto(list_page.url)
    rows = products(manager_page).locator("tr[data-id]")
    expect(rows).to_have_count(50)

    products(manager_page).get_by_text("Loading...").scroll_into_view_if_needed()
    expect(rows).to_have_count(60)
    row(products(manager_page), "Item 59").scroll_into_view_if_needed()
    drag(manager_page, row(products(manager_page), "Item 59"), picks(manager_page))
    save(manager_page)

    assert stored(list_page) == ["Item 59"]


def test_the_categories_can_be_searched_to_filter_the_products(manager_page: Page, list_page: ListPage) -> None:
    lights = Category.objects.create(name="Lights", slug="lights")
    lamps = Category.objects.create(name="Lamps", slug="lamps", parent=lights)
    Category.objects.create(name="Chairs", slug="chairs")
    product("Desk lamp").categories.add(lamps)
    product("Stool")
    manager_page.goto(list_page.url)

    options = manager_page.locator("#product-filters .ts-dropdown .option")
    manager_page.locator("#product-filters .ts-control").click()
    expect(options).to_have_count(5)  # All Categories, No Category, Chairs, Lights, Lamps
    expect(options.nth(4).get_by_text("Lights ›")).to_be_visible()  # every category shows its path
    manager_page.locator("#category-filter-ts-control").press_sequentially("lam")
    expect(options).to_have_count(1)
    expect(options.first.get_by_text("Lights ›")).to_be_visible()
    options.first.click()

    expect(row(products(manager_page), "Stool")).to_have_count(0)
    expect(row(products(manager_page), "Desk lamp")).to_be_visible()


def names_shown(table: Locator) -> list[str]:
    """The product names of a list's rows as the page shows them."""
    return [name.strip() for name in table.locator("tr[data-id] a").all_inner_texts()]


def test_the_page_shows_the_saved_list_in_its_order(manager_page: Page, list_page: ListPage) -> None:
    picked(list_page, "Lamp", "Table")
    for name in ("Apple", "Banana", "Cherry"):
        product(name)
    manager_page.goto(list_page.url)

    click_row(manager_page, products(manager_page), "Apple")
    click_row(manager_page, products(manager_page), "Cherry", ["ControlOrMeta"])
    drag(manager_page, row(products(manager_page), "Apple"), row(picks(manager_page), "Lamp"))
    save(manager_page)

    assert names_shown(picks(manager_page)) == ["Lamp", "Apple", "Cherry", "Table"]
    assert names_shown(products(manager_page)) == ["Banana"]


# SortableJS drags without the browser's drag and drop (its "fallback") on touch screens; then it never asks for the
# drag data, which the page must not depend on.
FALLBACK = """
document.addEventListener("DOMContentLoaded", () => {
    const create = Sortable.create;
    Sortable.create = (el, options) => create(el, Object.assign({}, options, {forceFallback: true}));
});
"""


def test_dragging_without_the_browsers_drag_and_drop_moves_the_rows(manager_page: Page, list_page: ListPage) -> None:
    picked(list_page, "Lamp", "Table")
    for name in ("Apple", "Banana", "Cherry"):
        product(name)
    manager_page.add_init_script(FALLBACK)
    manager_page.goto(list_page.url)

    click_row(manager_page, products(manager_page), "Apple")
    click_row(manager_page, products(manager_page), "Cherry", ["ControlOrMeta"])
    drag(manager_page, row(products(manager_page), "Apple"), row(picks(manager_page), "Lamp"))

    expect(row(picks(manager_page), "Cherry")).to_be_visible()
    save(manager_page)
    assert stored(list_page) == ["Lamp", "Apple", "Cherry", "Table"]


def test_a_product_dragged_over_the_list_fits_its_columns(manager_page: Page, list_page: ListPage) -> None:
    """While dragging, the product's row stands in the list as a preview; with fewer cells it would be shifted."""
    picked(list_page, "Lamp")
    product("Apple")
    manager_page.goto(list_page.url)

    box = row(picks(manager_page), "Lamp").bounding_box()
    assert box is not None
    move_to(manager_page, row(products(manager_page), "Apple"), box["x"] + 50, box["y"] + box["height"] - 3)

    preview = picks(manager_page).locator("tr", has_text="Apple")
    expect(preview).to_have_count(1)
    columns = manager_page.locator("#sortable-table").locator("xpath=..").locator("thead th").count()
    assert preview.locator("td").count() == columns
    manager_page.mouse.up()


@pytest.mark.parametrize("entries", [(), ("Lamp",)], ids=["empty list", "below the last row"])
def test_the_preview_of_a_dragged_product_stands_where_it_will_land(
    manager_page: Page, list_page: ListPage, entries: tuple
) -> None:
    """The space to drop on stays below the rows; the preview must not end up under it, at the bottom of the card."""
    picked(list_page, *entries)
    product("Apple")
    manager_page.goto(list_page.url)

    box = picks(manager_page).locator("tr.drop-space").bounding_box()
    assert box is not None
    move_to(manager_page, row(products(manager_page), "Apple"), box["x"] + 100, box["y"] + 100)

    rows = picks(manager_page).locator("tr")
    expect(rows.last).to_have_class(re.compile(r"\bdrop-space\b"))
    expect(rows.nth(len(entries))).to_contain_text("Apple")
    manager_page.mouse.up()
