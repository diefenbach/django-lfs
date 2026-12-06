"""A shop manager opens the dashboard, sees the revenue and the latest orders, and follows its links: an open order
state leads to the order list filtered by that state, an order and a top product to their pages."""

from playwright.sync_api import Page, expect

from lfs.addresses.models import Address
from lfs.catalog.models import Product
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
    expect(page.get_by_role("img", name="Revenue per day against the previous year")).to_be_visible()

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
