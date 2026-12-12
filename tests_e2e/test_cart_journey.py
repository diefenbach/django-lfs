"""Deleting a line in the cart: while the request runs, the line is dimmed and shows a spinner instead of its
delete icon."""

from playwright.sync_api import Page, Route, expect

from lfs.cart.models import CartItem
from lfs.catalog.models import Product


def open_cart_with_the_rose_bush(page: Page) -> None:
    """Puts the rose bush into the cart and opens the cart."""
    page.goto("/product/rose-bush/")
    page.get_by_role("button", name="Add to cart").click()
    page.get_by_role("link", name="Cart").click()
    # The cart's script reacts to clicks only once the page has loaded.
    page.wait_for_url("**/cart/", wait_until="load")


def hold_the_delete_request(page: Page) -> list[Route]:
    """Holds back the delete requests of the cart until the test lets them go on; returns the held routes."""
    held: list[Route] = []
    page.route("**/delete-cart-item/**", lambda route: held.append(route))
    return held


def test_the_line_shows_a_spinner_while_it_is_deleted(visitor_page: Page, rose_bush: Product) -> None:
    open_cart_with_the_rose_bush(visitor_page)
    held = hold_the_delete_request(visitor_page)
    line = visitor_page.locator(".cart-item").filter(has=visitor_page.get_by_role("link", name="Rose Bush"))

    line.get_by_role("button", name="Remove").click()

    expect(line.get_by_role("status")).to_be_visible()
    expect(line.locator(".bi-trash3-fill")).to_be_hidden()
    expect(line).to_have_css("opacity", "0.5")
    expect(line).to_have_css("pointer-events", "none")
    held[0].continue_()
    expect(visitor_page.get_by_role("heading", name="Your Cart is empty")).to_be_visible()
    expect(visitor_page.get_by_role("link", name="Rose Bush")).to_have_count(0)
    assert not CartItem.objects.exists()


def test_the_line_returns_to_normal_when_deleting_fails(visitor_page: Page, rose_bush: Product) -> None:
    open_cart_with_the_rose_bush(visitor_page)
    held = hold_the_delete_request(visitor_page)
    line = visitor_page.locator(".cart-item").filter(has=visitor_page.get_by_role("link", name="Rose Bush"))
    line.get_by_role("button", name="Remove").click()
    expect(line.get_by_role("status")).to_be_visible()

    held[0].abort()

    expect(line.get_by_role("status")).to_be_hidden()
    expect(line.locator(".bi-trash3-fill")).to_be_visible()
    expect(line).to_have_css("opacity", "1")
    expect(line).to_have_css("pointer-events", "auto")


def test_changing_the_amount_replaces_the_cart_instead_of_nesting_it(visitor_page: Page, rose_bush: Product) -> None:
    open_cart_with_the_rose_bush(visitor_page)
    field = visitor_page.get_by_role("textbox", name="Amount")

    field.fill("2")
    field.press("Tab")

    # 2 x 12.50
    expect(visitor_page.get_by_role("main").get_by_text("Total: 25.00 EUR")).to_be_visible()
    expect(visitor_page.locator("#cart-inline")).to_have_count(1)
    expect(visitor_page.locator(".ci .ci")).to_have_count(0)
