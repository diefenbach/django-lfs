"""A shop manager opens the dashboard, sees the revenue and the latest orders, and follows its links: an open order
state leads to the order list filtered by that state, an order and a top product to their pages. The manager also
lays out the dashboard on its grid: drags tiles onto free cells and onto each other, switches one on in the sidebar,
widens one and goes back to the default layout."""

import re

from playwright.sync_api import Locator, Page, expect

from lfs.addresses.models import Address
from lfs.catalog.models import Product
from lfs.manage.models import DashboardSettings
from lfs.order.models import Order, OrderItem
from lfs.order.settings import PAID, SUBMITTED


def order(state: int, price: float, number: str, product: Product) -> Order:
    address = Address.objects.create()
    o = Order.objects.create(invoice_address=address, shipping_address=address, state=state, price=price, number=number)
    OrderItem.objects.create(order=o, product=product, product_name=product.name, product_amount=2)
    return o


def test_dashboard_shows_the_figures_and_its_links_lead_to_the_lists(manager_page: Page, rose_bush: Product) -> None:
    paid = order(PAID, 100, "LFS-1", rose_bush)
    order(SUBMITTED, 25, "LFS-2", rose_bush)
    page = manager_page

    page.goto("/manage/dashboard/")
    expect(page.locator("#revenue-today")).to_contain_text("125.00")
    expect(page.get_by_role("img", name="Revenue per day of the last 30 days")).to_be_visible()

    page.get_by_role("button", name="Paid 1").click()
    orders = page.get_by_role("main").get_by_role("table")
    expect(orders.get_by_text(f"#{paid.id}")).to_be_visible()
    expect(orders.get_by_role("row")).to_have_count(2)  # the header and the paid order

    page.goto("/manage/dashboard/")
    page.get_by_role("link", name="LFS-1").click()
    expect(page).to_have_url(f"/manage/order/{paid.id}/")

    page.goto("/manage/dashboard/")
    page.get_by_role("link", name="Rose Bush").click()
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


def test_manager_lays_out_the_dashboard_on_its_grid(manager_page: Page, manager) -> None:
    page = manager_page
    page.set_viewport_size({"width": 1600, "height": 2200})  # the whole dashboard fits, so no scrolling while dragging
    page.goto("/manage/dashboard/")
    expect(page.locator('[draggable="true"]')).to_have_count(0)  # moving only in the customize mode

    page.get_by_role("button", name="Customize").click()
    expect(page.locator("#dashboard-sidebar")).to_be_visible()

    # A tile dropped on a free cell stands there; its old cells stay free, nothing moves up.
    drag(page, "top-products", free_cell(page, 4, 0))
    expect(cell(page, "top-products")).to_have_attribute("data-row", "4")
    expect(free_cell(page, 3, 2)).to_have_count(1)
    expect(free_cell(page, 3, 3)).to_have_count(1)
    expect(cell(page, "latest-orders")).to_have_attribute("data-row", "3")

    # A tile dropped on another one swaps with it.
    drag(page, "revenue-today", cell(page, "due-rating-mails"))
    expect(cell(page, "revenue-today")).to_have_attribute("data-col", "3")
    expect(cell(page, "due-rating-mails")).to_have_attribute("data-row", "1")

    # A tile switched on goes into the first free cells it fits into: the gap Top products left.
    page.locator("#dashboard-sidebar").get_by_role("switch", name="New customers of the last 30 days").check()
    expect(cell(page, "new-customers")).to_have_attribute("data-row", "3")
    expect(cell(page, "new-customers")).to_have_attribute("data-col", "2")

    # A widened tile pushes the tile in its way to the next free cell behind it.
    cell(page, "latest-orders").get_by_role("button", name="Width: Latest orders").click()
    with page.expect_response("**/manage/dashboard/resize/") as response:
        cell(page, "latest-orders").get_by_role("button", name="4 columns").click()
    assert response.value.ok
    expect(cell(page, "latest-orders")).to_have_attribute("style", re.compile(r"--span: 4;"))
    expect(cell(page, "new-customers")).to_have_attribute("data-row", "4")
    expect(cell(page, "new-customers")).to_have_attribute("data-col", "2")

    page.get_by_role("link", name="Done").click()
    expect(page.locator("#dashboard-sidebar")).to_have_count(0)
    expect(page.locator('[draggable="true"]')).to_have_count(0)
    expect(page.locator(".dashboard-free-cell")).to_have_count(0)
    page.reload()
    expect(cell(page, "top-products")).to_have_attribute("data-row", "4")
    stored = {entry["key"]: (entry["row"], entry["col"]) for entry in DashboardSettings.objects.get(user=manager).tiles}
    assert (stored["top-products"], stored["revenue-today"], stored["new-customers"]) == ((4, 0), (0, 3), (4, 2))

    page.get_by_role("button", name="Customize").click()
    page.locator("#dashboard-sidebar").get_by_role("button", name="Default").click()

    expect(cell(page, "top-products")).to_have_attribute("data-row", "3")
    expect(cell(page, "new-customers")).to_have_count(0)
    assert not DashboardSettings.objects.filter(user=manager).exists()
