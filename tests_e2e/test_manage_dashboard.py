"""A shop manager opens the dashboard, sees the revenue and the latest orders, and follows its links: an open order
state leads to the order list filtered by that state, an order and a top product to their pages. The manager also
lays out the dashboard on its grid: drags tiles onto free cells and onto each other, switches one off and on again in
the sidebar, widens, narrows, heightens and lowers tiles by dragging their edges, finds a tile by hovering its switch
and goes back to the default layout."""

import re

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
    expect(orders.get_by_text(f"#{paid.id}")).to_be_visible()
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
    """Drags the bottom (or ``top``) edge of the tile ``key`` into the middle of the row of ``target`` with the mouse,
    without releasing it yet."""
    page.wait_for_function("document.getAnimations().length === 0")
    box = cell(page, key).locator(f'.dashboard-resize-edge[data-edge="{edge}"]').bounding_box()
    to = target.bounding_box()
    assert box and to
    page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    page.mouse.down()
    page.mouse.move(box["x"] + box["width"] / 2, to["y"] + to["height"] / 2, steps=10)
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
    # Without the quick links the last cell of the sixth row is free, for the steps below.
    page.locator("#dashboard-sidebar").get_by_role("switch", name="Quick links").uncheck()
    expect(free_cell(page, 5, 3)).to_have_count(1)

    # A tile switched on goes into the first free cells it fits into: the top products, off by default, below the rest.
    page.locator("#dashboard-sidebar").get_by_role("switch", name="Top products of the last 30 days").check()
    expect(cell(page, "top-products")).to_have_attribute("data-row", "6")
    expect(cell(page, "top-products")).to_have_attribute("data-col", "0")

    # A tile dropped on a free cell stands there; its old cells stay free, nothing moves up.
    drag(page, "top-products", free_cell(page, 8, 0))
    expect(cell(page, "top-products")).to_have_attribute("data-row", "8")
    expect(free_cell(page, 6, 0)).to_have_count(1)
    expect(free_cell(page, 7, 1)).to_have_count(1)
    expect(cell(page, "latest-orders")).to_have_attribute("data-row", "4")

    # A tile dropped on another one swaps with it.
    drag(page, "revenue-today", cell(page, "revenue-month"))
    expect(cell(page, "revenue-today")).to_have_attribute("data-col", "3")
    expect(cell(page, "revenue-month")).to_have_attribute("data-col", "2")

    # A small tile switched on goes into the first free cell, next to the due rating mails; switched off, it leaves
    # its cell free, and switched on again, it goes back there.
    switch = page.locator("#dashboard-sidebar").get_by_role("switch", name="New customers of the last 30 days")
    switch.check()
    expect(cell(page, "new-customers")).to_have_attribute("data-row", "5")
    expect(cell(page, "new-customers")).to_have_attribute("data-col", "3")
    switch.uncheck()
    expect(cell(page, "new-customers")).to_have_count(0)
    expect(free_cell(page, 5, 3)).to_have_count(1)
    switch.check()
    expect(cell(page, "new-customers")).to_have_attribute("data-col", "3")

    # A tile widened by dragging its right edge makes its neighbour narrower, already while dragging.
    grab_edge(page, "revenue-per-day", cell(page, "reviews-to-moderate"))  # into column 2
    expect(cell(page, "revenue-per-month")).to_have_attribute("style", re.compile(r"--col: 4; --span: 1;"))
    release(page)
    expect(cell(page, "revenue-per-day")).to_have_attribute("style", re.compile(r"--span: 3;"))
    expect(cell(page, "revenue-per-month")).to_have_attribute("data-col", "3")

    # A neighbour that loses all its cells makes way: it moves on to the next free cell behind it.
    grab_edge(page, "latest-orders", cell(page, "out-of-stock"))  # into column 3
    expect(cell(page, "new-customers")).to_have_class(re.compile(r"\bdashboard-making-way\b"))
    release(page)
    expect(cell(page, "latest-orders")).to_have_attribute("data-col", "0")
    expect(cell(page, "latest-orders")).to_have_attribute("style", re.compile(r"--span: 4;"))
    expect(cell(page, "new-customers")).to_have_attribute("data-row", "6")
    expect(cell(page, "new-customers")).to_have_attribute("data-col", "3")

    # Dragged by its left edge, a tile keeps its right end, and its neighbour on the left gets narrower.
    grab_edge(page, "revenue-per-month", cell(page, "open-orders"), edge="start")  # into column 1
    expect(cell(page, "revenue-per-day")).to_have_attribute("style", re.compile(r"--col: 1; --span: 1;"))
    release(page)
    expect(cell(page, "revenue-per-month")).to_have_attribute("data-col", "1")
    expect(cell(page, "revenue-per-month")).to_have_attribute("style", re.compile(r"--span: 3;"))
    expect(cell(page, "revenue-per-day")).to_have_attribute("style", re.compile(r"--span: 1;"))

    # A wide tile at the left border of the grid is made narrower by its left edge.
    grab_edge(page, "top-products", cell(page, "open-orders"), edge="start")  # into column 1
    release(page)
    expect(cell(page, "top-products")).to_have_attribute("data-col", "1")
    expect(cell(page, "top-products")).to_have_attribute("style", re.compile(r"--span: 1;"))

    page.get_by_role("link", name="Done").click()
    expect(page.locator("#dashboard-sidebar")).to_have_count(0)
    expect(page.locator('[draggable="true"]')).to_have_count(0)
    expect(page.locator(".dashboard-free-cell")).to_have_count(0)
    page.reload()
    expect(cell(page, "top-products")).to_have_attribute("data-row", "8")
    stored = {entry["key"]: (entry["row"], entry["col"]) for entry in DashboardSettings.objects.get(user=manager).tiles}
    assert (stored["top-products"], stored["revenue-today"], stored["new-customers"]) == ((8, 1), (0, 3), (6, 3))

    # Default asks first: cancelled, the layout stays; confirmed, the default layout comes back.
    page.get_by_role("button", name="Customize").click()
    page.locator("#dashboard-sidebar").get_by_role("button", name="Default").click()
    modal = page.get_by_role("dialog", name="Restore the default layout?")
    modal.get_by_role("button", name="Cancel").click()
    expect(modal).to_be_hidden()
    expect(cell(page, "top-products")).to_have_attribute("data-row", "8")
    page.locator("#dashboard-sidebar").get_by_role("button", name="Default").click()
    modal.get_by_role("button", name="Restore default").click()
    expect(modal).to_be_hidden()

    expect(cell(page, "top-products")).to_have_count(0)
    expect(cell(page, "new-customers")).to_have_count(0)
    expect(cell(page, "latest-orders")).to_have_attribute("style", re.compile(r"--span: 2; --rowspan: 2;"))
    assert not DashboardSettings.objects.filter(user=manager).exists()


def test_manager_makes_tiles_taller_and_lower_by_their_bottom_edge(manager_page: Page, manager) -> None:
    page = manager_page
    page.set_viewport_size({"width": 1600, "height": 2200})  # the whole dashboard fits, so no scrolling while dragging
    page.goto("/manage/dashboard/")
    page.get_by_role("button", name="Customize").click()
    expect(page.locator("#dashboard-sidebar")).to_be_visible()

    # Dragged down into the next row, Revenue today takes two rows; Revenue this year below it makes way, already
    # while dragging, and moves on to the next free cell behind it.
    grab_bottom_edge(page, "revenue-today", cell(page, "revenue-year"))
    expect(cell(page, "revenue-today")).to_have_attribute("style", re.compile(r"--rowspan: 2;"))
    expect(cell(page, "revenue-year")).to_have_class(re.compile(r"\bdashboard-making-way\b"))
    release(page)
    expect(cell(page, "revenue-today")).to_have_attribute("style", re.compile(r"--rowspan: 2;"))
    expect(cell(page, "revenue-year")).to_have_attribute("data-row", "6")
    expect(cell(page, "revenue-year")).to_have_attribute("data-col", "0")

    # Dragged up into its first row, the latest orders take one row and leave the cells below free.
    grab_bottom_edge(page, "latest-orders", cell(page, "reviews-to-moderate"))
    release(page)
    expect(cell(page, "latest-orders")).to_have_attribute("style", re.compile(r"--rowspan: 1;"))
    expect(free_cell(page, 5, 0)).to_have_count(1)
    expect(free_cell(page, 5, 1)).to_have_count(1)

    # A tile takes three rows at most: dragged four rows down, the revenue per month reaches three and the tiles in
    # its way make way.
    grab_bottom_edge(page, "revenue-per-month", cell(page, "due-rating-mails"))
    expect(cell(page, "revenue-per-month")).to_have_attribute("style", re.compile(r"--rowspan: 3;"))
    expect(cell(page, "reviews-to-moderate")).to_have_class(re.compile(r"\bdashboard-making-way\b"))
    expect(cell(page, "due-rating-mails")).not_to_have_class(re.compile(r"\bdashboard-making-way\b"))
    release(page)
    expect(cell(page, "revenue-per-month")).to_have_attribute("style", re.compile(r"--rowspan: 3;"))

    heights = {entry["key"]: entry["height"] for entry in DashboardSettings.objects.get(user=manager).tiles}
    assert (heights["revenue-today"], heights["latest-orders"], heights["revenue-per-month"]) == (2, 1, 3)
    page.reload()
    expect(cell(page, "revenue-per-month")).to_have_attribute("style", re.compile(r"--rowspan: 3;"))


def test_manager_makes_tiles_taller_and_lower_by_their_top_edge(manager_page: Page, manager) -> None:
    page = manager_page
    page.set_viewport_size({"width": 1600, "height": 2200})
    page.goto("/manage/dashboard/")
    page.get_by_role("button", name="Customize").click()
    expect(page.locator("#dashboard-sidebar")).to_be_visible()
    # A tile one row high in the first row has no top edge; one below it has.
    expect(cell(page, "revenue-month").locator('[data-edge="top"]')).to_have_count(0)
    expect(cell(page, "revenue-year").locator('[data-edge="top"]')).to_have_count(1)

    # Dragged up into the first row, Revenue this year takes two rows and keeps its bottom; Revenue today above it
    # makes way, already while dragging, and moves on to the next free cell behind it.
    grab_bottom_edge(page, "revenue-year", cell(page, "revenue-today"), edge="top")
    expect(cell(page, "revenue-year")).to_have_attribute(
        "style", re.compile(r"--row: 1; --col: 3; --span: 1; --rowspan: 2;")
    )
    expect(cell(page, "revenue-today")).to_have_class(re.compile(r"\bdashboard-making-way\b"))
    release(page)
    expect(cell(page, "revenue-year")).to_have_attribute("data-row", "0")
    expect(cell(page, "revenue-year")).to_have_attribute("style", re.compile(r"--rowspan: 2;"))
    expect(cell(page, "revenue-today")).to_have_attribute("data-row", "6")

    # Dragged down again, it gets shorter from the top and leaves the cell above free.
    grab_bottom_edge(page, "revenue-year", cell(page, "average-order-value"), edge="top")
    release(page)
    expect(cell(page, "revenue-year")).to_have_attribute("data-row", "1")
    expect(cell(page, "revenue-year")).to_have_attribute("style", re.compile(r"--rowspan: 1;"))
    expect(free_cell(page, 0, 2)).to_have_count(1)

    # Dragged up four rows, the latest orders reach three rows at most; the revenue per day above them gets lower.
    grab_bottom_edge(page, "latest-orders", cell(page, "greeting"), edge="top")
    expect(cell(page, "latest-orders")).to_have_attribute(
        "style", re.compile(r"--row: 4; --col: 1; --span: 2; --rowspan: 3;")
    )
    expect(cell(page, "revenue-per-day")).to_have_attribute(
        "style", re.compile(r"--row: 3; --col: 1; --span: 2; --rowspan: 1;")
    )
    release(page)

    stored = {entry["key"]: entry for entry in DashboardSettings.objects.get(user=manager).tiles}
    assert (stored["latest-orders"]["row"], stored["latest-orders"]["height"]) == (3, 3)
    assert (stored["revenue-per-day"]["row"], stored["revenue-per-day"]["height"]) == (2, 1)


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

    # With the keyboard: the focus moves from the greeting's switch to the one of the open orders.
    sidebar.get_by_role("switch", name="Greeting").focus()
    page.keyboard.press("Tab")
    expect(sidebar.get_by_role("switch", name="Open orders")).to_be_focused()
    expect(marked).to_have_count(1)
    expect(cell(page, "open-orders")).to_have_class(re.compile(r"\bdashboard-highlight\b"))
    expect(sidebar.locator(".form-check").filter(has_text="Open orders")).not_to_have_css(
        "background-color", "rgba(0, 0, 0, 0)"
    )


def test_quick_links_lead_to_the_most_used_areas_and_can_be_switched_off(manager_page: Page) -> None:
    page = manager_page
    page.set_viewport_size({"width": 1600, "height": 1200})
    page.goto("/manage/dashboard/")
    quick_links = page.locator("#quick-links")
    expect(cell(page, "quick-links")).to_have_attribute("data-row", "5")  # shown by default, in the last cell of the
    expect(cell(page, "quick-links")).to_have_attribute("data-col", "3")  # sixth row, next to the due rating mails
    for name in ("Orders", "Products", "Categories"):
        expect(quick_links.get_by_role("link", name=name)).to_be_visible()

    page.get_by_role("button", name="Customize").click()
    switch = page.locator("#dashboard-sidebar").get_by_role("switch", name="Quick links")
    switch.uncheck()
    expect(cell(page, "quick-links")).to_have_count(0)
    expect(free_cell(page, 5, 3)).to_have_count(1)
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
    page.locator("#dashboard-sidebar").get_by_role("switch", name="Revenue this month").uncheck()
    expect(free_cell(page, 0, 3)).to_be_visible()

    grab_edge(page, "revenue-today", free_cell(page, 0, 3))  # into column 3
    release(page)

    expect(cell(page, "revenue-today")).to_have_attribute("style", re.compile(r"--span: 2;"))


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
