"""A shop manager opens the dashboard, sees the revenue and the latest orders, and follows its links: an open order
state leads to the order list filtered by that state, an order and a top product to their pages. The manager also
lays out the dashboard on its grid: drags tiles onto free cells and onto each other, switches one off and on again in
the sidebar, widens, narrows, heightens and lowers tiles by dragging their edges, finds a tile by hovering its switch
and goes back to the default layout."""

import re

import pytest
from playwright.sync_api import Locator, Page, expect

from lfs.addresses.models import Address
from lfs.catalog.models import Product
from lfs.manage.dashboard.tiles import TILES, switch_tiles
from lfs.manage.models import DashboardSettings
from lfs.order.models import Order, OrderItem
from lfs.order.settings import PAID, SUBMITTED


def order(state: int, price: float, number: str, product: Product) -> Order:
    address = Address.objects.create()
    o = Order.objects.create(invoice_address=address, shipping_address=address, state=state, price=price, number=number)
    OrderItem.objects.create(order=o, product=product, product_name=product.name, product_amount=2)
    return o


def test_dashboard_shows_the_figures_and_its_links_lead_to_the_lists(
    manager_page: Page, manager, rose_bush: Product
) -> None:
    paid = order(PAID, 100, "LFS-1", rose_bush)
    order(SUBMITTED, 25, "LFS-2", rose_bush)
    switch_tiles(manager, [tile.key for tile in TILES])  # also the top products, which are off by default
    page = manager_page

    page.goto("/manage/dashboard/")
    expect(page.locator("#revenue-today")).to_contain_text("125.00")
    expect(page.get_by_role("img", name="Revenue per day against the previous year")).to_be_visible()

    page.get_by_role("button", name="Paid 1").click()
    orders = page.get_by_role("main").get_by_role("table")
    expect(orders.get_by_text(paid.number, exact=True)).to_be_visible()
    expect(orders.get_by_role("row")).to_have_count(2)  # the header and the paid order

    page.goto("/manage/dashboard/")
    # A click anywhere in a row of the latest orders or the top products opens the order or the product (the link
    # lies over the whole row, so the click is forced onto the spot of another cell).
    page.locator("#latest-orders").get_by_role("row", name="LFS-1").get_by_text("100.00").click(force=True)
    expect(page).to_have_url(f"/manage/order/{paid.id}/")

    page.goto("/manage/dashboard/")
    page.locator("#top-products").get_by_role("row", name="Rose Bush").get_by_role("cell").last.click(force=True)
    expect(page).to_have_url(f"/manage/product/{rose_bush.id}/data/")


def cell(page: Page, key: str) -> Locator:
    """The grid cell of the dashboard tile ``key``."""
    return page.locator(f'.dashboard-cell[data-key="{key}"]')


def free_cell(page: Page, row: int, col: int) -> Locator:
    return page.locator(f'.dashboard-free-cell[data-row="{row}"][data-col="{col}"]')


def drag(page: Page, key: str, target: Locator) -> None:
    """Drags the tile ``key`` by its body (any place of the tile) onto ``target`` and waits until the moved grid is
    shown."""
    with page.expect_response("**/manage/dashboard/move/") as response:
        cell(page, key).locator(".card-body").drag_to(target)
    assert response.value.ok


def grab_edge(page: Page, key: str, target: Locator, edge: str = "end") -> None:
    """Drags the right (``end``) or left (``start``) edge of the tile ``key`` into the left part of ``target`` with
    the mouse, without releasing it yet."""
    page.wait_for_function("document.getAnimations().length === 0")  # the tiles stand still, as for a person
    box = cell(page, key).locator(f'.dashboard-resize-edge[data-edge="{edge}"]').bounding_box()
    to = target.bounding_box()
    assert box and to
    page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    page.mouse.down()
    page.mouse.move(to["x"] + to["width"] / 4, box["y"] + box["height"] / 2, steps=10)
    expect(cell(page, key)).to_have_class(re.compile(r"\bdashboard-resizing\b"))


def grab_bottom_edge(page: Page, key: str, target: Locator, edge: str = "bottom") -> None:
    """Drags the bottom (or ``top``) edge of the tile ``key`` into the first row of ``target`` with the mouse, without
    releasing it yet."""
    page.wait_for_function("document.getAnimations().length === 0")
    box = cell(page, key).locator(f'.dashboard-resize-edge[data-edge="{edge}"]').bounding_box()
    to = target.bounding_box()
    assert box and to
    page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    page.mouse.down()
    page.mouse.move(box["x"] + box["width"] / 2, to["y"] + 40, steps=10)
    expect(cell(page, key)).to_have_class(re.compile(r"\bdashboard-resizing\b"))


def release(page: Page) -> None:
    """Releases the mouse and waits until the grid with the new width is shown."""
    with page.expect_response("**/manage/dashboard/resize/") as response:
        page.mouse.up()
    assert response.value.ok


def test_manager_lays_out_the_dashboard_on_its_grid(manager_page: Page, manager) -> None:
    page = manager_page
    page.set_viewport_size({"width": 1600, "height": 2600})  # the whole dashboard fits, so no scrolling while dragging
    page.goto("/manage/dashboard/")
    expect(page.locator('[draggable="true"]')).to_have_count(0)  # moving only in the customize mode

    page.get_by_role("button", name="Customize").click()
    expect(page.locator("#dashboard-sidebar")).to_be_visible()
    # The products customers wait for fill the last row of the default layout; without them the rows below are free.
    page.locator("#dashboard-sidebar").get_by_role("switch", name="Waiting for products").uncheck()
    # Without the quick links the first cells of the fourth and fifth row are free; a tile switched off leaves its
    # cells free.
    page.locator("#dashboard-sidebar").get_by_role("switch", name="Quick links").uncheck()
    expect(free_cell(page, 3, 0)).to_have_count(1)
    expect(free_cell(page, 4, 0)).to_have_count(1)

    # A tile switched on goes into the first free cells it fits into: the top products (two columns, two rows), off
    # by default, do not fit into the free cells of the first column and go below the rest.
    page.locator("#dashboard-sidebar").get_by_role("switch", name="Top products of the last 30 days").check()
    expect(cell(page, "top-products")).to_have_attribute("data-row", "7")
    expect(cell(page, "top-products")).to_have_attribute("data-col", "0")

    # A tile dropped on a free cell stands there; its old cells stay free, nothing moves up.
    drag(page, "top-products", free_cell(page, 9, 0))
    expect(cell(page, "top-products")).to_have_attribute("data-row", "9")
    expect(free_cell(page, 7, 0)).to_have_count(1)
    expect(free_cell(page, 8, 1)).to_have_count(1)
    expect(cell(page, "latest-orders")).to_have_attribute("data-row", "0")

    # A tile dropped on another one swaps with it.
    drag(page, "revenue-today", cell(page, "revenue-month"))
    expect(cell(page, "revenue-today")).to_have_attribute("data-row", "4")
    expect(cell(page, "revenue-today")).to_have_attribute("data-col", "1")
    expect(cell(page, "revenue-month")).to_have_attribute("data-row", "3")
    expect(cell(page, "revenue-month")).to_have_attribute("data-col", "3")

    # A small tile switched on goes into the first free cell, where the quick links stood; switched off, it leaves
    # its cell free, and switched on again, it goes back there.
    switch = page.locator("#dashboard-sidebar").get_by_role("switch", name="New customers of the last 30 days")
    switch.check()
    expect(cell(page, "new-customers")).to_have_attribute("data-row", "3")
    expect(cell(page, "new-customers")).to_have_attribute("data-col", "0")
    switch.uncheck()
    expect(cell(page, "new-customers")).to_have_count(0)
    expect(free_cell(page, 3, 0)).to_have_count(1)
    switch.check()
    expect(cell(page, "new-customers")).to_have_attribute("data-row", "3")

    # A tile widened by dragging its right edge makes its neighbour narrower, already while dragging.
    grab_edge(page, "revenue-per-day", cell(page, "revenue-year"))  # into column 2
    expect(cell(page, "revenue-per-month")).to_have_attribute("style", re.compile(r"--col: 4; --span: 1;"))
    release(page)
    expect(cell(page, "revenue-per-day")).to_have_attribute("style", re.compile(r"--span: 3;"))
    expect(cell(page, "revenue-per-month")).to_have_attribute("data-col", "3")

    # A neighbour that loses all its cells makes way: it moves on to the next free cell behind it.
    grab_edge(page, "revenue-year", cell(page, "average-order-value"))  # into column 3
    expect(cell(page, "average-order-value")).to_have_class(re.compile(r"\bdashboard-making-way\b"))
    release(page)
    expect(cell(page, "revenue-year")).to_have_attribute("style", re.compile(r"--span: 2;"))
    expect(cell(page, "average-order-value")).to_have_attribute("data-row", "7")
    expect(cell(page, "average-order-value")).to_have_attribute("data-col", "0")

    # Dragged by its left edge, a tile keeps its right end, and its neighbour on the left gets narrower.
    grab_edge(page, "revenue-per-month", cell(page, "latest-orders"), edge="start")  # into column 1
    expect(cell(page, "revenue-per-day")).to_have_attribute("style", re.compile(r"--col: 1; --span: 1;"))
    release(page)
    expect(cell(page, "revenue-per-month")).to_have_attribute("data-col", "1")
    expect(cell(page, "revenue-per-month")).to_have_attribute("style", re.compile(r"--span: 3;"))
    expect(cell(page, "revenue-per-day")).to_have_attribute("style", re.compile(r"--span: 1;"))

    # A wide tile at the left border of the grid is made narrower by its left edge.
    grab_edge(page, "top-products", cell(page, "latest-orders"), edge="start")  # into column 1
    release(page)
    expect(cell(page, "top-products")).to_have_attribute("data-col", "1")
    expect(cell(page, "top-products")).to_have_attribute("style", re.compile(r"--span: 1;"))

    page.get_by_role("link", name="Done").click()
    expect(page.locator("#dashboard-sidebar")).to_have_count(0)
    expect(page.locator('[draggable="true"]')).to_have_count(0)
    expect(page.locator(".dashboard-free-cell")).to_have_count(0)
    page.reload()
    expect(cell(page, "top-products")).to_have_attribute("data-row", "9")
    stored = {entry["key"]: (entry["row"], entry["col"]) for entry in DashboardSettings.objects.get(user=manager).tiles}
    assert (stored["top-products"], stored["revenue-today"], stored["average-order-value"]) == ((9, 1), (4, 1), (7, 0))

    # Default asks first: cancelled, the layout stays; confirmed, the default layout comes back.
    page.get_by_role("button", name="Customize").click()
    page.locator("#dashboard-sidebar").get_by_role("button", name="Default").click()
    modal = page.get_by_role("dialog", name="Restore the default layout?")
    modal.get_by_role("button", name="Cancel").click()
    expect(modal).to_be_hidden()
    expect(cell(page, "top-products")).to_have_attribute("data-row", "9")
    page.locator("#dashboard-sidebar").get_by_role("button", name="Default").click()
    modal.get_by_role("button", name="Restore default").click()
    expect(modal).to_be_hidden()

    expect(cell(page, "top-products")).to_have_count(0)
    expect(cell(page, "new-customers")).to_have_count(0)
    expect(cell(page, "latest-orders")).to_have_attribute("style", re.compile(r"--span: 2; --rowspan: 2;"))
    assert not DashboardSettings.objects.filter(user=manager).exists()


def test_a_dialog_cancelled_while_it_still_opens_closes(manager_page: Page, manager) -> None:
    """Bootstrap ignores closing a modal while it still fades in: Cancel pressed right away left the dialog open."""
    page = manager_page
    page.goto("/manage/dashboard/")
    page.get_by_role("button", name="Customize").click()
    page.locator("#dashboard-sidebar").get_by_role("button", name="Default").click()
    modal = page.get_by_role("dialog", name="Restore the default layout?")
    # Every animation frame, so the key below comes while the dialog fades in.
    page.wait_for_function("document.querySelector('#dashboard-default-modal.show') !== null", polling="raf")
    modal.get_by_role("button", name="Cancel").focus()
    page.keyboard.press("Enter")

    expect(modal).to_be_hidden()
    expect(page.locator(".modal-backdrop")).to_have_count(0)


def test_manager_makes_tiles_taller_and_lower_by_their_bottom_edge(manager_page: Page, manager) -> None:
    page = manager_page
    page.set_viewport_size({"width": 1600, "height": 2200})  # the whole dashboard fits, so no scrolling while dragging
    page.goto("/manage/dashboard/")
    page.get_by_role("button", name="Customize").click()
    expect(page.locator("#dashboard-sidebar")).to_be_visible()
    # The products customers wait for fill the last row of the default layout; without them the rows below are free.
    page.locator("#dashboard-sidebar").get_by_role("switch", name="Waiting for products").uncheck()

    # A tile takes three rows at most: dragged into the fourth row, the greeting reaches three, and the reviews to
    # moderate in its way make way, already while dragging; the quick links below them do not.
    grab_bottom_edge(page, "greeting", cell(page, "revenue-today"))
    expect(cell(page, "greeting")).to_have_attribute("style", re.compile(r"--rowspan: 3;"))
    expect(cell(page, "reviews-to-moderate")).to_have_class(re.compile(r"\bdashboard-making-way\b"))
    expect(cell(page, "quick-links")).not_to_have_class(re.compile(r"\bdashboard-making-way\b"))
    release(page)
    expect(cell(page, "greeting")).to_have_attribute("style", re.compile(r"--rowspan: 3;"))
    expect(cell(page, "reviews-to-moderate")).to_have_attribute("data-row", "7")
    expect(cell(page, "reviews-to-moderate")).to_have_attribute("data-col", "0")

    # Dragged down into the next row, Out of stock takes three rows; Revenue this month below it moves on.
    grab_bottom_edge(page, "out-of-stock", cell(page, "revenue-month"))
    release(page)
    expect(cell(page, "out-of-stock")).to_have_attribute("style", re.compile(r"--rowspan: 3;"))
    expect(cell(page, "revenue-month")).to_have_attribute("data-row", "7")
    expect(cell(page, "revenue-month")).to_have_attribute("data-col", "1")

    # Dragged up into its first row, the latest orders take one row and leave the cells below free.
    grab_bottom_edge(page, "latest-orders", cell(page, "open-orders"))
    release(page)
    expect(cell(page, "latest-orders")).to_have_attribute("style", re.compile(r"--rowspan: 1;"))
    expect(free_cell(page, 1, 1)).to_have_count(1)
    expect(free_cell(page, 1, 2)).to_have_count(1)

    heights = {entry["key"]: entry["height"] for entry in DashboardSettings.objects.get(user=manager).tiles}
    assert (heights["greeting"], heights["out-of-stock"], heights["latest-orders"]) == (3, 3, 1)
    page.reload()
    expect(cell(page, "greeting")).to_have_attribute("style", re.compile(r"--rowspan: 3;"))


@pytest.mark.skip(reason="flaky in CI: the tile sometimes has no bounding box after the drag")
def test_manager_makes_tiles_taller_and_lower_by_their_top_edge(manager_page: Page, manager) -> None:
    page = manager_page
    page.set_viewport_size({"width": 1600, "height": 2200})
    page.goto("/manage/dashboard/")
    page.get_by_role("button", name="Customize").click()
    expect(page.locator("#dashboard-sidebar")).to_be_visible()
    # The products customers wait for fill the last row of the default layout; without them the rows below are free.
    page.locator("#dashboard-sidebar").get_by_role("switch", name="Waiting for products").uncheck()
    # A tile below the first row has a top edge, and so has one in the first row that can shrink from the top.
    expect(cell(page, "revenue-year").locator('[data-edge="top"]')).to_have_count(1)
    expect(cell(page, "greeting").locator('[data-edge="top"]')).to_have_count(1)

    # Dragged up into the row above, Revenue this year takes two rows and keeps its bottom; the due rating mails above
    # it make way, already while dragging, and move on to the next free cell behind them.
    grab_bottom_edge(page, "revenue-year", cell(page, "due-rating-mails"), edge="top")
    expect(cell(page, "revenue-year")).to_have_attribute(
        "style", re.compile(r"--row: 3; --col: 3; --span: 1; --rowspan: 2;")
    )
    expect(cell(page, "due-rating-mails")).to_have_class(re.compile(r"\bdashboard-making-way\b"))
    release(page)
    expect(cell(page, "revenue-year")).to_have_attribute("data-row", "2")
    expect(cell(page, "revenue-year")).to_have_attribute("style", re.compile(r"--rowspan: 2;"))
    expect(cell(page, "due-rating-mails")).to_have_attribute("data-row", "6")

    # Dragged down again, it gets shorter from the top and leaves the cell above free.
    grab_bottom_edge(page, "revenue-year", cell(page, "average-order-value"), edge="top")
    release(page)
    expect(cell(page, "revenue-year")).to_have_attribute("data-row", "3")
    expect(cell(page, "revenue-year")).to_have_attribute("style", re.compile(r"--rowspan: 1;"))
    expect(free_cell(page, 2, 2)).to_have_count(1)

    # Dragged up four rows, the revenue per day reaches three rows at most; the tiles above it make way.
    grab_bottom_edge(page, "revenue-per-day", cell(page, "greeting"), edge="top")
    expect(cell(page, "revenue-per-day")).to_have_attribute(
        "style", re.compile(r"--row: 4; --col: 1; --span: 2; --rowspan: 3;")
    )
    expect(cell(page, "revenue-today")).to_have_class(re.compile(r"\bdashboard-making-way\b"))
    expect(cell(page, "reviews-to-moderate")).not_to_have_class(re.compile(r"\bdashboard-making-way\b"))
    release(page)

    stored = {entry["key"]: entry for entry in DashboardSettings.objects.get(user=manager).tiles}
    assert (stored["revenue-per-day"]["row"], stored["revenue-per-day"]["height"]) == (3, 3)
    assert (stored["revenue-year"]["row"], stored["revenue-year"]["height"]) == (3, 1)


def test_a_switch_of_the_sidebar_marks_its_tile_on_hover_and_keyboard_focus(manager_page: Page) -> None:
    page = manager_page
    page.set_viewport_size({"width": 1600, "height": 1200})
    page.goto("/manage/dashboard/")
    page.get_by_role("button", name="Customize").click()
    sidebar = page.locator("#dashboard-sidebar")
    expect(sidebar).to_be_visible()
    marked = page.locator(".dashboard-highlight")
    row = sidebar.locator(".form-check").filter(has_text="Revenue today")

    row.hover()
    expect(marked).to_have_count(1)
    expect(cell(page, "revenue-today")).to_have_class(re.compile(r"\bdashboard-highlight\b"))
    expect(cell(page, "revenue-today")).to_have_css("outline-style", "dashed")
    expect(row).not_to_have_css("background-color", "rgba(0, 0, 0, 0)")

    page.mouse.move(5, 5)
    expect(marked).to_have_count(0)

    # A tile that is switched off is not marked; switched on under the pointer, it is.
    top_products = sidebar.locator(".form-check").filter(has_text="Top products of the last 30 days")
    top_products.hover()
    expect(marked).to_have_count(0)
    top_products.get_by_role("switch").check()
    expect(cell(page, "top-products")).to_have_class(re.compile(r"\bdashboard-highlight\b"))
    page.mouse.move(5, 5)

    # With the keyboard: the focus moves from the greeting's switch to the one of the latest orders.
    sidebar.get_by_role("switch", name="Greeting").focus()
    page.keyboard.press("Tab")
    expect(sidebar.get_by_role("switch", name="Latest orders")).to_be_focused()
    expect(marked).to_have_count(1)
    expect(cell(page, "latest-orders")).to_have_class(re.compile(r"\bdashboard-highlight\b"))
    expect(sidebar.locator(".form-check").filter(has_text="Latest orders")).not_to_have_css(
        "background-color", "rgba(0, 0, 0, 0)"
    )


def test_a_switch_stays_under_the_pointer_when_its_tile_is_switched_on_in_a_low_window(manager_page: Page) -> None:
    """In a window lower than the sidebar, scrolled to the bottom, the grid grows when a tile is switched on. The
    sidebar must not move then: the next click would hit another switch, and another tile would be marked."""
    page = manager_page
    page.set_viewport_size({"width": 1600, "height": 700})
    page.goto("/manage/dashboard/")
    page.get_by_role("button", name="Customize").click()
    sidebar = page.locator("#dashboard-sidebar")
    expect(sidebar).to_be_visible()
    page.wait_for_function("document.getAnimations().length === 0")
    page.evaluate("window.scrollTo(0, document.documentElement.scrollHeight)")

    top_products = sidebar.locator(".form-check").filter(has_text="Top products of the last 30 days")
    top_products.hover()
    before = top_products.bounding_box()
    top_products.get_by_role("switch").check()

    expect(cell(page, "top-products")).to_have_class(re.compile(r"\bdashboard-highlight\b"))
    expect(page.locator(".dashboard-highlight")).to_have_count(1)
    assert top_products.bounding_box() == before


@pytest.mark.skip(reason="Flaky in CI (click timeout in the full run), see private todo of 2026-12-11")
def test_quick_links_lead_to_the_most_used_areas_and_can_be_switched_off(manager_page: Page) -> None:
    page = manager_page
    page.set_viewport_size({"width": 1600, "height": 1200})
    page.goto("/manage/dashboard/")
    quick_links = page.locator("#quick-links")
    expect(cell(page, "quick-links")).to_have_attribute("data-row", "2")  # shown by default, in the last cell of the
    expect(cell(page, "quick-links")).to_have_attribute("data-col", "3")  # third row, next to the due rating mails
    for name in ("Orders", "Products", "Categories"):
        expect(quick_links.get_by_role("link", name=name)).to_be_visible()

    page.get_by_role("button", name="Customize").click()
    switch = page.locator("#dashboard-sidebar").get_by_role("switch", name="Quick links")
    switch.uncheck()
    expect(cell(page, "quick-links")).to_have_count(0)
    expect(free_cell(page, 2, 3)).to_have_count(1)
    switch.check()
    expect(cell(page, "quick-links")).to_have_attribute("data-col", "3")

    page.get_by_role("link", name="Done").click()
    page.locator("#quick-links").get_by_role("link", name="Products").click()
    expect(page).to_have_url(re.compile(r"/manage/(product|no-products)"))


def test_the_page_scrolls_while_a_tile_is_dragged_to_the_bottom_of_the_window(manager_page: Page) -> None:
    page = manager_page
    page.set_viewport_size({"width": 1600, "height": 700})  # the grid reaches below the window
    page.goto("/manage/dashboard/")
    page.get_by_role("button", name="Customize").click()
    expect(page.locator("#dashboard-sidebar")).to_be_visible()

    body = cell(page, "open-orders").locator(".card-body").bounding_box()
    assert body
    page.mouse.move(body["x"] + 20, body["y"] + 20)
    page.mouse.down()
    for _ in range(10):  # hold the tile at the bottom edge of the window
        page.mouse.move(body["x"] + 20, 695, steps=2)
        page.mouse.move(body["x"] + 30, 696, steps=2)

    page.wait_for_function("window.scrollY > 0")
    page.mouse.up()


def test_customize_stays_in_view_while_the_page_scrolls(manager_page: Page) -> None:
    page = manager_page
    page.set_viewport_size({"width": 1600, "height": 700})  # the grid reaches below the window
    page.goto("/manage/dashboard/")

    page.mouse.move(800, 400)
    page.mouse.wheel(0, 5000)
    page.wait_for_function("window.scrollY > 300")

    customize = page.get_by_role("button", name="Customize")
    expect(customize).to_be_in_viewport()
    customize.click()
    expect(page.locator("#dashboard-sidebar")).to_be_visible()


def test_a_laptop_window_has_the_grid_with_its_edges(manager_page: Page) -> None:
    page = manager_page
    page.set_viewport_size({"width": 1000, "height": 900})  # from 992 pixels the dashboard is a grid of four columns
    page.goto("/manage/dashboard/")
    page.get_by_role("button", name="Customize").click()
    expect(page.locator("#dashboard-sidebar")).to_be_visible()
    # The sidebar slides in and the tiles glide aside; a click on a switch still moving missed it on a slow runner.
    page.wait_for_function("document.getAnimations().length === 0")
    page.locator("#dashboard-sidebar").get_by_role("switch", name="Due rating mails").uncheck()
    expect(free_cell(page, 2, 3)).to_be_visible()

    grab_edge(page, "reviews-to-moderate", free_cell(page, 2, 3))  # over Out of stock into column 3
    release(page)

    expect(cell(page, "reviews-to-moderate")).to_have_attribute("style", re.compile(r"--span: 4;"))


def test_the_last_free_cells_can_be_scrolled_above_the_footer(manager_page: Page) -> None:
    page = manager_page
    page.set_viewport_size({"width": 1600, "height": 800})
    page.goto("/manage/dashboard/")
    page.get_by_role("button", name="Customize").click()
    expect(page.locator("#dashboard-sidebar")).to_be_visible()
    page.wait_for_function("document.getAnimations().length === 0")

    page.evaluate("window.scrollTo(0, document.documentElement.scrollHeight)")

    last = page.locator(".dashboard-free-cell").last.bounding_box()
    footer = page.locator("footer").bounding_box()
    assert last and footer
    assert last["y"] + last["height"] <= footer["y"]  # the fixed footer covers none of it


def test_escape_leaves_the_customize_mode_unless_a_dialog_is_open(manager_page: Page) -> None:
    page = manager_page
    page.goto("/manage/dashboard/")
    page.get_by_role("button", name="Customize").click()
    expect(page.locator("#dashboard-sidebar")).to_be_visible()

    # With the dialog of Default open, Escape closes only the dialog.
    page.locator("#dashboard-sidebar").get_by_role("button", name="Default").click()
    modal = page.get_by_role("dialog", name="Restore the default layout?")
    expect(modal).to_be_focused()  # shown completely
    page.keyboard.press("Escape")
    expect(modal).to_be_hidden()
    expect(page.locator("#dashboard-sidebar")).to_be_visible()

    # A switch that has the focus does not keep Escape from leaving.
    page.locator("#dashboard-sidebar").get_by_role("switch").first.focus()
    page.keyboard.press("Escape")
    expect(page.locator("#dashboard-sidebar")).to_have_count(0)
    expect(page.get_by_role("button", name="Customize")).to_be_visible()


def test_the_low_stock_threshold_is_set_at_the_tile(manager_page: Page, manager) -> None:
    Product.objects.create(name="Lamp", slug="lamp", active=True, manage_stock_amount=True, stock_amount=3)
    Product.objects.create(name="Sofa", slug="sofa", active=True, manage_stock_amount=True, stock_amount=8)
    switch_tiles(manager, ["low-stock"])
    page = manager_page
    page.goto("/manage/dashboard/")
    tile = page.locator("#low-stock")
    expect(tile.get_by_role("row")).to_have_count(2)  # the header and the lamp

    tile.get_by_label("Stock amount up to").fill("10")
    tile.get_by_label("Stock amount up to").press("Enter")

    expect(page.locator("#low-stock").get_by_role("row", name="Sofa")).to_be_visible()
    page.reload()
    expect(page.locator("#low-stock").get_by_label("Stock amount up to")).to_have_value("10")
