"""A shop manager opens the dashboard, sees the revenue and the latest orders, and follows its links: an open order
state leads to the order list filtered by that state, an order and a top product to their pages. The manager also
customizes the dashboard: switches tiles on and off, drags one to the front and resets to the defaults."""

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


def column(page: Page, key: str) -> Locator:
    """The column of the dashboard tile ``key``: what SortableJS moves."""
    return page.locator(f"#{key}").locator("xpath=..")


def drag_before(page: Page, source: Locator, target: Locator) -> None:
    """Drags the tile column ``source`` by its handle onto the left edge of ``target``, so that it lands before it.

    The mouse moves in steps: SortableJS only moves an item when it sees the pointer pass over the other items. Both
    must be in the viewport (the test's window is tall enough for the whole dashboard).
    """
    start = source.locator(".handle").bounding_box()
    end = target.bounding_box()
    assert start is not None and end is not None
    page.mouse.move(start["x"] + start["width"] / 2, start["y"] + start["height"] / 2)
    page.mouse.down()
    x, y = end["x"] + 20, end["y"] + end["height"] / 2
    page.mouse.move(x, y, steps=30)
    # SortableJS moves no item while it animates the last move, so the pointer keeps wiggling over the target until
    # the item lies before it; released earlier, the drag is lost.
    before = "([source, target]) => !!(source.compareDocumentPosition(target) & Node.DOCUMENT_POSITION_FOLLOWING)"
    handles = [source.element_handle(), target.element_handle()]
    for wiggle in range(20):
        if page.evaluate(before, handles):
            break
        page.wait_for_timeout(50)
        page.mouse.move(x + wiggle % 2 + 1, y)
    assert page.evaluate(before, handles)
    page.mouse.up()


def test_manager_switches_tiles_on_and_off_sorts_them_and_resets_them(manager_page: Page, manager) -> None:
    page = manager_page
    page.set_viewport_size({"width": 1400, "height": 2000})  # the whole dashboard fits, so no scrolling while dragging
    page.goto("/manage/dashboard/")

    # Customize lists every tile with a switch: switch one on that is off by default and one off.
    page.get_by_role("button", name="Customize").click()
    page.get_by_role("switch", name="New customers of the last 30 days").check()
    page.get_by_role("switch", name="Revenue today").uncheck()
    page.get_by_role("button", name="Save").click()

    status_tiles = page.locator('[data-section="status"] section.card')
    expect(page.locator("#revenue-today")).to_have_count(0)
    expect(status_tiles.last).to_have_id("new-customers")

    # The tiles are sorted on the dashboard itself; the order is saved at once.
    with page.expect_response("**/manage/dashboard/sort/") as response:
        drag_before(page, column(page, "new-customers"), column(page, "revenue-month"))
    assert response.value.status == 204
    page.reload()
    expect(status_tiles.first).to_have_id("new-customers")
    stored = DashboardSettings.objects.get(user=manager).tiles
    assert stored.index("new-customers") < stored.index("revenue-month")
    assert "revenue-today" not in stored

    page.get_by_role("button", name="Customize").click()
    page.get_by_role("button", name="Reset").click()

    expect(status_tiles.first).to_have_id("revenue-today")
    expect(page.locator("#new-customers")).to_have_count(0)
    assert not DashboardSettings.objects.filter(user=manager).exists()
