"""Requests the shop's scripts send while the visitor works on a page: a late answer to an earlier request never
replaces the answer to the visitor's last change, and a request that fails tells the visitor so instead of doing
nothing."""

import re

import pytest
from playwright.sync_api import Error, Page, Route, expect

from lfs.cart.models import CartItem
from lfs.catalog.models import Product
from lfs.catalog.settings import LIST, SELECT
from lfs.customer.models import Customer
from lfs.shipping.models import ShippingMethod
from lfs.tax.models import Tax
from tests_e2e.test_checkout_journey import fill_invoice_address, go_to_review, start_checkout
from tests_e2e.test_variants_journey import shirt_with_sizes, sign  # noqa: F401 (a fixture)

FAILED = "The request failed. Please try again."


class FirstRequestHeld:
    """Holds back the first request to ``url``; later ones go through. ``answer_late`` lets the first one go on, as a
    slow network would deliver it after the later ones."""

    def __init__(self, page: Page, url: str | re.Pattern[str]) -> None:
        self.page = page
        self.held: list[Route] = []
        page.route(url, self._handle)

    def _handle(self, route: Route) -> None:
        if self.held:
            route.continue_()
        else:
            self.held.append(route)

    def answer_late(self) -> None:
        try:
            self.held[0].continue_()
        except Error:
            pass  # the page has cancelled the request
        # Time for the page to show the late answer, if it still takes it.
        self.page.wait_for_timeout(500)


def open_cart(page: Page) -> None:
    """Puts the rose bush (12.50) into the cart and opens the cart."""
    page.goto("/product/rose-bush/")
    page.get_by_role("button", name="Add to cart").click()
    page.get_by_role("link", name="Cart").click()
    # The cart's script reacts to changes only once the page has loaded.
    page.wait_for_url("**/cart/", wait_until="load")


def change_amount(page: Page, amount: int) -> None:
    """Enters ``amount`` and leaves the field, which updates the cart once (Enter would also submit the form)."""
    field = page.get_by_role("textbox", name="Amount")
    field.fill(str(amount))
    field.press("Tab")


@pytest.fixture
def express(tax: Tax) -> ShippingMethod:
    """A second shipping method next to the standard one."""
    return ShippingMethod.objects.create(name="Express", active=True, price=9.9, tax=tax, priority=2)


def open_shipping_and_payment(page: Page) -> None:
    """Checks out the rose bush as a guest up to the step where shipping and payment are chosen."""
    start_checkout(page)
    page.get_by_role("main").get_by_role("link", name="Checkout").click()
    fill_invoice_address(page)
    page.get_by_role("button", name="Next").click()
    expect(page.get_by_role("heading", name="Shipping and payment")).to_be_visible()
    page.wait_for_load_state("load")


# Late answers


def test_live_search_shows_the_suggestions_of_the_last_search_term(visitor_page: Page, tax: Tax) -> None:
    for name in ("Rose Bush", "Tulip Bulbs"):
        Product.objects.create(name=name, slug=name.lower().replace(" ", "-"), price=5, tax=tax, active=True)
    visitor_page.goto("/")
    tulip = FirstRequestHeld(visitor_page, re.compile(r"/livesearch/"))
    search = visitor_page.get_by_role("searchbox", name="Search")
    with visitor_page.expect_request(re.compile(r"/livesearch/\?q=tulip")):
        search.press_sequentially("tulip")
    search.select_text()
    search.press_sequentially("rose")
    suggestions = visitor_page.locator("#livesearch-result")
    expect(suggestions.get_by_role("link", name="Rose Bush")).to_be_visible()

    tulip.answer_late()

    expect(suggestions.get_by_role("link", name="Rose Bush")).to_be_visible()
    expect(suggestions.get_by_role("link", name="Tulip Bulbs")).to_have_count(0)


def test_the_product_page_shows_the_variant_chosen_last(visitor_page: Page, tax: Tax) -> None:
    shirt_with_sizes(tax, LIST)
    visitor_page.goto("/product/shirt/")
    visitor_page.wait_for_load_state("load")
    first = FirstRequestHeld(visitor_page, "**/select-variant/")
    row = lambda size: visitor_page.locator("label").filter(  # noqa: E731
        has=visitor_page.get_by_role("radio", name=re.compile(rf"\b{size} Shirt {size}\b"))
    )
    with visitor_page.expect_request("**/select-variant/"):
        row("M").click()
    row("L").click()
    expect(visitor_page.get_by_role("heading", level=1)).to_have_text("Shirt L")

    first.answer_late()

    expect(visitor_page.get_by_role("heading", level=1)).to_have_text("Shirt L")
    assert visitor_page.url.endswith("/product/shirt-l/")


def test_the_checkout_shows_the_shipping_method_chosen_last(
    visitor_page: Page, rose_bush: Product, standard_shipping: ShippingMethod, express: ShippingMethod
) -> None:
    open_shipping_and_payment(visitor_page)
    first = FirstRequestHeld(visitor_page, "**/changed-checkout/")
    with visitor_page.expect_request("**/changed-checkout/"):
        visitor_page.get_by_role("radio", name="Express").check()
    with visitor_page.expect_response("**/changed-checkout/"):
        visitor_page.get_by_role("radio", name="Standard").check()

    first.answer_late()

    expect(visitor_page.get_by_role("radio", name="Standard")).to_be_checked()
    assert Customer.objects.get().selected_shipping_method == standard_shipping


def test_the_cart_shows_the_amount_entered_last(visitor_page: Page, rose_bush: Product) -> None:
    open_cart(visitor_page)
    first = FirstRequestHeld(visitor_page, "**/refresh-cart/")
    with visitor_page.expect_request("**/refresh-cart/"):
        change_amount(visitor_page, 2)
    with visitor_page.expect_response("**/refresh-cart/"):
        change_amount(visitor_page, 3)

    first.answer_late()

    # 3 x 12.50
    expect(visitor_page.get_by_role("main").get_by_text("Total: 37.50 EUR")).to_be_visible()
    expect(visitor_page.get_by_role("textbox", name="Amount")).to_have_value("3")
    assert CartItem.objects.get().amount == 3


# Failed requests


def fail_with_500(page: Page, url: str | re.Pattern[str]) -> None:
    """Lets every request to ``url`` be answered with a server error page, as Django sends it."""
    page.route(url, lambda route: route.fulfill(status=500, content_type="text/html", body="<h1>Server Error</h1>"))


def test_a_failed_live_search_says_so(visitor_page: Page) -> None:
    visitor_page.goto("/")
    fail_with_500(visitor_page, re.compile(r"/livesearch/"))

    visitor_page.get_by_role("searchbox", name="Search").press_sequentially("rose")

    expect(visitor_page.get_by_role("alert").filter(has_text=FAILED)).to_be_visible()


def test_a_variant_that_cannot_be_loaded_says_so_and_keeps_the_shown_variant_chosen(
    visitor_page: Page, tax: Tax
) -> None:
    """No answer at all, as when the connection is lost: the radio of the variant shown stays checked."""
    shirt_with_sizes(tax, LIST)
    visitor_page.goto("/product/shirt/")
    visitor_page.wait_for_load_state("load")
    visitor_page.route("**/select-variant/", lambda route: route.abort())

    visitor_page.locator("label").filter(
        has=visitor_page.get_by_role("radio", name=re.compile(r"\bM Shirt M\b"))
    ).click()

    expect(visitor_page.get_by_role("alert").filter(has_text=FAILED)).to_be_visible()
    expect(visitor_page.get_by_role("heading", level=1)).to_have_text("Shirt L")
    expect(visitor_page.get_by_role("radio", name=re.compile(r"\bL Shirt L\b"))).to_be_checked()


def test_a_variant_chosen_by_its_properties_that_cannot_be_loaded_keeps_the_shown_variant_chosen(
    visitor_page: Page, tax: Tax
) -> None:
    shirt_with_sizes(tax, SELECT)
    visitor_page.goto("/product/shirt/")
    visitor_page.wait_for_load_state("load")
    visitor_page.route("**/select-variant-from-properties/", lambda route: route.abort())
    size = visitor_page.get_by_role("group", name="Size")

    size.get_by_text("M", exact=True).click()

    expect(visitor_page.get_by_role("alert").filter(has_text=FAILED)).to_be_visible()
    expect(size.get_by_role("radio", name="L")).to_be_checked()


@pytest.mark.usefixtures("sign")
def test_a_price_of_chosen_options_that_cannot_be_calculated_says_so(visitor_page: Page) -> None:
    visitor_page.goto("/product/sign/")
    visitor_page.wait_for_load_state("load")
    fail_with_500(visitor_page, "**/calculate-price/**")

    visitor_page.get_by_role("main").get_by_role("combobox").select_option(label="Gold / 5.00 EUR")

    expect(visitor_page.get_by_role("alert").filter(has_text=FAILED)).to_be_visible()


def test_a_failed_cart_change_says_so(visitor_page: Page, rose_bush: Product) -> None:
    open_cart(visitor_page)
    fail_with_500(visitor_page, "**/refresh-cart/")

    change_amount(visitor_page, 2)

    expect(visitor_page.get_by_role("alert").filter(has_text=FAILED)).to_be_visible()
    assert CartItem.objects.get().amount == 1


def test_a_failed_change_of_shipping_says_so(
    visitor_page: Page, rose_bush: Product, standard_shipping: ShippingMethod, express: ShippingMethod
) -> None:
    open_shipping_and_payment(visitor_page)
    fail_with_500(visitor_page, "**/changed-checkout/")

    visitor_page.get_by_role("radio", name="Express").check()

    expect(visitor_page.get_by_role("alert").filter(has_text=FAILED)).to_be_visible()


def test_a_failed_voucher_says_so(visitor_page: Page, rose_bush: Product, standard_shipping: ShippingMethod) -> None:
    go_to_review(visitor_page)
    fail_with_500(visitor_page, "**/checkout/set-voucher")
    review = visitor_page.get_by_role("main")

    review.get_by_role("textbox", name="Voucher code").fill("SPRING5")
    review.get_by_role("button", name="Apply").click()

    expect(visitor_page.get_by_role("alert").filter(has_text=FAILED)).to_be_visible()
