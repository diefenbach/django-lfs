"""The lists of the management load their rows page by page while the manager scrolls them, instead of showing page
numbers: the reviews and the orders, a filtered list, the selection of the image library, and the sidebar beside an
order, which shows the open order marked however far down the list it is."""

import pytest
from playwright.sync_api import Locator, Page, expect

from lfs.addresses.models import Address
from lfs.catalog.models import Image, Product
from lfs.order.models import Order
from reviews.models import Review


def scroll_to_end(rows: Locator) -> None:
    """Scroll the list down to the last of the rows it shows so far."""
    rows.last.scroll_into_view_if_needed()


@pytest.fixture
def orders(shop) -> list[Order]:
    """120 orders, every second one of Jane and the others of Bob; the list shows the newest first."""
    address = Address.objects.create()
    return [
        Order.objects.create(
            invoice_address=address,
            shipping_address=address,
            customer_firstname="Jane" if n % 2 else "Bob",
            customer_lastname=f"No{n:03}",
        )
        for n in range(120)
    ]


def test_scrolling_the_reviews_loads_the_next_ones(manager_page: Page, shop) -> None:
    lamp = Product.objects.create(name="Lamp", slug="lamp")
    for n in range(70):
        Review.objects.create(content=lamp, user_name=f"Reviewer {n:02}", score=4, comment="Nice")
    manager_page.goto("/manage/reviews/")
    rows = manager_page.locator("tr.review-row")
    expect(rows).to_have_count(50)
    expect(manager_page.locator("[data-list-count]")).to_have_text("Count: 70")

    scroll_to_end(rows)

    expect(rows).to_have_count(70)
    expect(rows.first).to_contain_text("Reviewer 69")
    expect(rows.last).to_contain_text("Reviewer 00")
    expect(manager_page.locator("[data-load-more]")).to_have_count(0)


def test_scrolling_the_orders_loads_the_next_ones(manager_page: Page, orders: list[Order]) -> None:
    manager_page.goto("/manage/orders/")
    rows = manager_page.locator("tr.order-row")
    expect(rows).to_have_count(50)

    scroll_to_end(rows)
    expect(rows).to_have_count(100)
    scroll_to_end(rows)

    expect(rows).to_have_count(120)
    expect(rows.last).to_contain_text("No000")


def test_scrolling_the_filtered_orders_loads_only_matching_ones(manager_page: Page, orders: list[Order]) -> None:
    manager_page.goto("/manage/orders/")
    manager_page.get_by_placeholder("Filter by name or order number...").fill("Jane")
    manager_page.get_by_role("button", name="Apply").click()
    rows = manager_page.locator("tr.order-row")
    expect(rows).to_have_count(50)
    expect(manager_page.locator("[data-list-count]")).to_have_text("Count: 60")

    scroll_to_end(rows)

    expect(rows).to_have_count(60)
    expect(rows.filter(has_text="Bob")).to_have_count(0)


def test_the_order_sidebar_shows_the_open_order_marked_far_down(manager_page: Page, orders: list[Order]) -> None:
    oldest = orders[0]  # the last of 120, on the last page of the sidebar (orders 19 to 0)
    manager_page.goto(f"/manage/order/{oldest.id}/")
    sidebar = manager_page.locator("#navigation a[data-id]")
    current = manager_page.locator('#navigation [aria-current="page"]')
    expect(current).to_contain_text(f"Order number {oldest.id}")
    expect(current).to_be_in_viewport()
    expect(sidebar).to_have_count(20)

    manager_page.get_by_role("link", name="Load previous").click()

    expect(sidebar).to_have_count(70)
    expect(sidebar.first).to_contain_text(f"Order number {orders[69].id}")
    expect(current).to_contain_text(f"Order number {oldest.id}")

    sidebar.filter(has_text=f"Order number {orders[3].id}").click()
    expect(current).to_contain_text(f"Order number {orders[3].id}")


def test_select_all_marks_the_images_loaded_on_scroll(manager_page: Page, shop) -> None:
    for n in range(60):
        Image.objects.create(title=f"Image {n:02}")
    manager_page.goto("/manage/images/")
    images = manager_page.locator("[data-item]")
    expect(images).to_have_count(50)

    manager_page.locator("[data-load-more]").scroll_into_view_if_needed()  # the end of the list
    expect(images).to_have_count(60)
    manager_page.get_by_role("button", name="Select all").click()

    expect(manager_page.locator("[data-item].is-removed")).to_have_count(60)
    expect(manager_page.locator(".lfs-action-bar")).to_be_visible()


def test_images_loaded_on_scroll_turn_deselect_all_back_into_select_all(manager_page: Page, shop) -> None:
    """Catches a button that still says "Deselect all" after the next page of images arrived unmarked: clicking it
    would unmark the first page instead of marking the new images."""
    for n in range(60):
        Image.objects.create(title=f"Image {n:02}")
    manager_page.goto("/manage/images/")
    images = manager_page.locator("[data-item]")
    expect(images).to_have_count(50)
    manager_page.get_by_role("button", name="Select all", exact=True).click()
    expect(manager_page.get_by_role("button", name="Deselect all", exact=True)).to_be_visible()

    manager_page.locator("[data-load-more]").scroll_into_view_if_needed()
    expect(images).to_have_count(60)
    manager_page.get_by_role("button", name="Select all", exact=True).click()

    expect(manager_page.locator("[data-item].is-removed")).to_have_count(60)
