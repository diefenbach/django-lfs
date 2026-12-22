"""Shipping costs in the checkout and the order: free shipping from a cart price on, and a shipping method per country.

The cart shows the goods only; the customer chooses country and shipping in the checkout.
"""

from decimal import Decimal

import pytest
from playwright.sync_api import Page, expect

from lfs.catalog.models import Product
from lfs.core.models import Country
from lfs.criteria.models import CartPriceCriterion, CountryCriterion, Criterion
from lfs.order.models import Order
from lfs.shipping.models import ShippingMethod, ShippingMethodPrice
from lfs.tax.models import Tax
from tests_e2e.test_checkout_journey import fill_invoice_address


@pytest.fixture
def standard(tax: Tax) -> ShippingMethod:
    """Standard shipping within Germany for 4.90, free for a cart of more than 50.00."""
    method = ShippingMethod.objects.create(name="Standard", active=True, price=4.9, tax=tax, priority=1)
    CountryCriterion.objects.create(content=method, operator=Criterion.IS_SELECTED).value.add(
        Country.objects.get(code="de")
    )
    free = ShippingMethodPrice.objects.create(shipping_method=method, price=0, active=True)
    CartPriceCriterion.objects.create(content=free, operator=CartPriceCriterion.GREATER_THAN, value=50)
    return method


@pytest.fixture
def international(tax: Tax) -> ShippingMethod:
    """Shipping to every other country for 14.90."""
    method = ShippingMethod.objects.create(name="International", active=True, price=14.9, tax=tax, priority=2)
    CountryCriterion.objects.create(content=method, operator=Criterion.IS_NOT_SELECTED).value.add(
        Country.objects.get(code="de")
    )
    return method


def open_cart_with(page: Page, amount: int) -> None:
    """Puts the rose bush (12.50) into the cart and opens the cart with the given amount."""
    page.goto("/product/rose-bush/")
    page.get_by_role("textbox", name="Quantity").fill(str(amount))
    page.get_by_role("button", name="Add to cart").click()
    page.get_by_role("link", name="Cart").click()
    # The cart's script reacts to changes only once the page has loaded.
    page.wait_for_url("**/cart/", wait_until="load")


def go_to_review_from_the_cart(page: Page, zip_code: str = "10115", city: str = "Berlin") -> None:
    """Checks out the cart as a guest with the given place of the address, up to the last step."""
    page.get_by_role("main").get_by_role("link", name="Checkout").click()
    page.get_by_role("main").get_by_role("link", name="Checkout").click()
    fill_invoice_address(page)
    address = page.get_by_role("main")
    address.get_by_role("textbox", name="Zip Code").fill(zip_code)
    address.get_by_role("textbox", name="City").fill(city)
    page.get_by_role("button", name="Next").click()
    page.get_by_role("button", name="Next").click()
    expect(page.get_by_role("heading", name="Review and order")).to_be_visible()


@pytest.mark.parametrize(
    "amount, goods, total",
    [
        # 4 x 12.50 is not more than 50.00: plus 4.90 shipping
        (4, "50.00", "54.90"),
        # 5 x 12.50 is more than 50.00: no shipping costs
        (5, "62.50", "62.50"),
    ],
)
def test_shipping_is_free_from_a_cart_price_on(
    visitor_page: Page,
    rose_bush: Product,
    standard: ShippingMethod,
    international: ShippingMethod,
    amount: int,
    goods: str,
    total: str,
) -> None:
    open_cart_with(visitor_page, amount)
    expect(visitor_page.get_by_role("main").get_by_text(f"Total: {goods} EUR")).to_be_visible()

    go_to_review_from_the_cart(visitor_page)

    expect(visitor_page.get_by_role("main").get_by_text(f"Total: {total} EUR")).to_be_visible()


def test_another_country_gets_its_own_shipping_method_also_in_the_order(
    visitor_page: Page, rose_bush: Product, standard: ShippingMethod, international: ShippingMethod
) -> None:
    open_cart_with(visitor_page, 1)
    visitor_page.get_by_role("main").get_by_role("link", name="Checkout").click()
    visitor_page.get_by_role("main").get_by_role("link", name="Checkout").click()
    fill_invoice_address(visitor_page)
    address = visitor_page.get_by_role("main")
    # An Austrian zip code has four digits.
    address.get_by_role("combobox", name="Country").select_option(label="Österreich")
    address.get_by_role("textbox", name="Zip Code").fill("1010")
    address.get_by_role("textbox", name="City").fill("Wien")
    visitor_page.get_by_role("button", name="Next").click()
    expect(visitor_page.get_by_role("radio", name="International")).to_be_checked()
    expect(visitor_page.get_by_role("radio", name="Standard")).to_have_count(0)
    visitor_page.get_by_role("button", name="Next").click()
    # 12.50 plus 14.90 shipping
    expect(visitor_page.get_by_text("Total: 27.40 EUR")).to_be_visible()
    visitor_page.get_by_role("button", name="Buy now").click()

    expect(visitor_page.get_by_role("heading", name="Thank you for your order!")).to_be_visible()
    order = Order.objects.get()
    assert (order.shipping_method, order.shipping_price) == (international, Decimal("14.90"))
    assert order.shipping_address.country.code == "at"
