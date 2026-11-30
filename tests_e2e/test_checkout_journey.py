"""A visitor buys a product without registering, and the shop manager then finds the order in the management
interface."""

import re

import pytest
from django.core import mail
from playwright.sync_api import Page, expect

from lfs.catalog.models import Product
from lfs.order.models import Order
from lfs.shipping.models import ShippingMethod
from lfs.tax.models import Tax


@pytest.fixture
def rose_bush(tax: Tax) -> Product:
    """An active product that costs 12.50 (gross)."""
    return Product.objects.create(
        name="Rose Bush", slug="rose-bush", sku="rose", price=12.5, tax=tax, active=True
    )


@pytest.fixture
def standard_shipping(tax: Tax) -> ShippingMethod:
    """The only shipping method, for 4.90 (gross)."""
    return ShippingMethod.objects.create(
        name="Standard", active=True, price=4.9, tax=tax
    )


def fill_invoice_address(page: Page) -> None:
    """Fills the invoice address on the first checkout step.

    The fields are found by role: the hidden shipping address has fields with the same labels.
    """
    main = page.get_by_role("main")
    for label, value in [
        ("Firstname", "Jane"),
        ("Lastname", "Doe"),
        ("Street", "Garden Way 1"),
        ("Zip Code", "10115"),
        ("City", "Berlin"),
        ("Phone", "030 1234"),
        ("E-Mail", "jane@example.com"),
    ]:
        main.get_by_role("textbox", name=label).fill(value)


def test_visitor_orders_with_prepayment_and_manager_sees_the_order(
    visitor_page: Page,
    manager_page: Page,
    rose_bush: Product,
    standard_shipping: ShippingMethod,
) -> None:
    visitor_page.goto("/product/rose-bush/")
    visitor_page.get_by_role("button", name="Add to cart").click()
    expect(
        visitor_page.get_by_role("heading", name="This product has been added to cart")
    ).to_be_visible()

    visitor_page.get_by_role("link", name="Cart").click()
    amount = visitor_page.get_by_label("Amount")
    amount.fill("2")
    amount.press("Tab")
    # 2 x 12.50 plus 4.90 shipping
    expect(visitor_page.get_by_text("Total: 29.90 EUR")).to_be_visible()

    visitor_page.get_by_role("link", name="Checkout").click()
    visitor_page.get_by_role("main").get_by_role("link", name="Checkout").click()
    fill_invoice_address(visitor_page)
    visitor_page.get_by_role("button", name="Next").click()

    visitor_page.get_by_role("radio", name="Prepayment").check()
    visitor_page.get_by_role("button", name="Next").click()

    review = visitor_page.get_by_role("main")
    expect(
        review.get_by_text("Jane Doe Garden Way 1 10115 Berlin").first
    ).to_be_visible()
    expect(review.get_by_text("Total: 29.90 EUR")).to_be_visible()
    review.get_by_role("button", name="Buy now").click()

    expect(visitor_page.get_by_role("heading", name="Thank you!")).to_be_visible()
    order = Order.objects.get()
    assert order.price == pytest.approx(29.90)
    assert order.customer_email == "jane@example.com"
    assert (order.invoice_address.firstname, order.invoice_address.city) == (
        "Jane",
        "Berlin",
    )
    assert order.payment_method.name == "Prepayment"
    assert order.shipping_method == standard_shipping
    assert [(item.product, item.product_amount) for item in order.items.all()] == [
        (rose_bush, 2)
    ]
    assert [message.to for message in mail.outbox] == [["jane@example.com"]]
    assert "Rose Bush" in mail.outbox[0].body

    manager_page.goto("/manage/orders/")
    expect(
        manager_page.get_by_role("main").get_by_text("Jane Doe").first
    ).to_be_visible()
    manager_page.goto(f"/manage/order/{order.id}/")
    main = manager_page.get_by_role("main")
    expect(main.get_by_text("jane@example.com").first).to_be_visible()
    expect(main.get_by_text(re.compile(r"29[.,]90")).first).to_be_visible()


def test_cart_is_empty_after_the_order(
    visitor_page: Page, rose_bush: Product, standard_shipping
) -> None:
    visitor_page.goto("/product/rose-bush/")
    visitor_page.get_by_role("button", name="Add to cart").click()
    visitor_page.get_by_role("link", name="Cart").click()
    visitor_page.get_by_role("link", name="Checkout").click()
    visitor_page.get_by_role("main").get_by_role("link", name="Checkout").click()
    fill_invoice_address(visitor_page)
    visitor_page.get_by_role("button", name="Next").click()
    visitor_page.get_by_role("button", name="Next").click()
    visitor_page.get_by_role("button", name="Buy now").click()
    expect(visitor_page.get_by_role("heading", name="Thank you!")).to_be_visible()

    visitor_page.get_by_role("link", name="Cart").click()
    expect(visitor_page.get_by_role("link", name="Rose Bush")).to_have_count(0)
