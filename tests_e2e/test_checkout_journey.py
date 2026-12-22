"""Buying in the shop: as a guest (the manager then finds the order in the management interface), after
registering during checkout, as a customer who logs in, and with a voucher."""

from decimal import Decimal

import datetime
import re
import time

import pytest
from django.contrib.auth.models import User
from django.core import mail
from playwright.sync_api import Page, expect

from lfs.catalog.models import Product
from lfs.customer.models import Customer
from lfs.order.models import Order
from lfs.shipping.models import ShippingMethod
from lfs.tax.models import Tax
from lfs.voucher.models import Voucher
from lfs.voucher.settings import ABSOLUTE


def start_checkout(page: Page) -> None:
    """Puts the rose bush into the cart and opens the checkout, which first offers login, registration or buying
    as a guest."""
    page.goto("/product/rose-bush/")
    page.get_by_role("button", name="Add to cart").click()
    page.get_by_role("link", name="Cart").click()
    page.get_by_role("link", name="Checkout").click()
    expect(page.get_by_role("heading", name="Checkout", exact=True)).to_be_visible()


def checkout_form(page: Page, button: str):
    """The form on the checkout's first page with the given submit button ("Login" or "Register")."""
    return page.get_by_role("main").locator("form").filter(has=page.get_by_role("button", name=button))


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
    expect(visitor_page.get_by_role("heading", name="This product has been added to cart")).to_be_visible()

    visitor_page.get_by_role("link", name="Cart").click()
    # The cart's script reacts to changes only once the page has loaded; a human cannot type sooner.
    visitor_page.wait_for_url("**/cart/", wait_until="load")
    amount = visitor_page.get_by_label("Amount")
    amount.fill("2")
    amount.press("Tab")
    # The cart shows the goods only (2 x 12.50); the checkout adds the shipping costs.
    expect(visitor_page.get_by_text("Total: 25.00 EUR")).to_be_visible()
    expect(visitor_page.get_by_text("plus shipping costs")).to_be_visible()

    visitor_page.get_by_role("link", name="Checkout").click()
    visitor_page.get_by_role("main").get_by_role("link", name="Checkout").click()
    fill_invoice_address(visitor_page)
    visitor_page.get_by_role("button", name="Next").click()

    visitor_page.get_by_role("radio", name="Prepayment").check()
    visitor_page.get_by_role("button", name="Next").click()

    review = visitor_page.get_by_role("main")
    expect(review.get_by_text("Jane Doe Garden Way 1 10115 Berlin").first).to_be_visible()
    # 2 x 12.50 plus 4.90 shipping
    expect(review.get_by_text("Total: 29.90 EUR")).to_be_visible()
    review.get_by_role("button", name="Buy now").click()

    expect(visitor_page.get_by_role("heading", name="Thank you for your order!")).to_be_visible()
    thanks = visitor_page.get_by_role("main")
    expect(thanks.get_by_role("link", name="Rose Bush")).to_be_visible()
    expect(thanks.get_by_text("2 × 12.50 EUR")).to_be_visible()
    order = Order.objects.get()
    assert order.price == Decimal("29.90")
    assert order.customer_email == "jane@example.com"
    assert (order.invoice_address.firstname, order.invoice_address.city) == (
        "Jane",
        "Berlin",
    )
    assert order.payment_method.name == "Prepayment"
    assert order.shipping_method == standard_shipping
    assert [(item.product, item.product_amount) for item in order.items.all()] == [(rose_bush, 2)]
    assert [message.to for message in mail.outbox] == [["jane@example.com"]]
    assert "Rose Bush" in mail.outbox[0].body

    manager_page.goto("/manage/orders/")
    expect(manager_page.get_by_role("main").get_by_text("Jane Doe").first).to_be_visible()
    manager_page.goto(f"/manage/order/{order.id}/")
    main = manager_page.get_by_role("main")
    expect(main.get_by_text("jane@example.com").first).to_be_visible()
    expect(main.get_by_text(re.compile(r"29[.,]90")).first).to_be_visible()


def test_cart_is_empty_after_the_order(visitor_page: Page, rose_bush: Product, standard_shipping) -> None:
    start_checkout(visitor_page)
    visitor_page.get_by_role("main").get_by_role("link", name="Checkout").click()
    fill_invoice_address(visitor_page)
    visitor_page.get_by_role("button", name="Next").click()
    visitor_page.get_by_role("button", name="Next").click()
    visitor_page.get_by_role("button", name="Buy now").click()
    expect(visitor_page.get_by_role("heading", name="Thank you for your order!")).to_be_visible()

    visitor_page.get_by_role("link", name="Cart").click()
    expect(visitor_page.get_by_role("link", name="Rose Bush")).to_have_count(0)


def test_visitor_registers_during_checkout_and_orders(
    visitor_page: Page, rose_bush: Product, standard_shipping, mocker
) -> None:
    start_checkout(visitor_page)
    register = checkout_form(visitor_page, "Register")
    register.get_by_label("E-mail").fill("jane@example.com")
    register.get_by_label(re.compile(r"^\s*Password")).fill("Secret-pass-42")
    register.get_by_label("Confirm password").fill("Secret-pass-42")
    # The registration refuses forms sent back within 3 seconds as bots; a human needs longer to fill it in.
    mocker.patch("lfs.customer.forms.time").time.return_value = time.time() + 10
    register.get_by_role("button", name="Register").click()

    expect(visitor_page.get_by_role("heading", name="Enter addresses")).to_be_visible()
    expect(visitor_page.get_by_role("button", name="My account")).to_be_visible()
    expect(visitor_page.get_by_role("main").get_by_role("textbox", name="E-Mail")).to_have_value("jane@example.com")
    fill_invoice_address(visitor_page)
    visitor_page.get_by_role("button", name="Next").click()
    visitor_page.get_by_role("button", name="Next").click()
    visitor_page.get_by_role("button", name="Buy now").click()

    expect(visitor_page.get_by_role("heading", name="Thank you for your order!")).to_be_visible()
    user = User.objects.get(email="jane@example.com")
    assert user.check_password("Secret-pass-42")
    assert Order.objects.get().user == user


def test_customer_logs_in_during_checkout_and_finds_the_order_in_the_account(
    visitor_page: Page, rose_bush: Product, customer: Customer, standard_shipping
) -> None:
    start_checkout(visitor_page)
    login = checkout_form(visitor_page, "Login")
    login.get_by_label("E-mail").fill("jane@example.com")
    login.get_by_label(re.compile(r"^\s*Password")).fill("Secret-pass-42")
    login.get_by_role("button", name="Login").click()

    expect(visitor_page.get_by_role("heading", name="Enter addresses")).to_be_visible()
    main = visitor_page.get_by_role("main")
    expect(main.get_by_role("textbox", name="Firstname")).to_have_value("Jane")
    expect(main.get_by_role("textbox", name="City")).to_have_value("Berlin")
    main.get_by_role("button", name="Next").click()
    visitor_page.get_by_role("button", name="Next").click()
    visitor_page.get_by_role("button", name="Buy now").click()
    expect(visitor_page.get_by_role("heading", name="Thank you for your order!")).to_be_visible()

    order = Order.objects.get()
    assert order.user == customer.user
    visitor_page.goto("/my-orders/")
    # 12.50 plus 4.90 shipping
    # Each order is a link that names its number, date, state and total.
    expect(visitor_page.get_by_role("link", name=re.compile(r"^1 .* Submitted 17\.40 EUR$"))).to_be_visible()


def test_login_with_wrong_password_is_refused(
    visitor_page: Page, rose_bush: Product, customer: Customer, standard_shipping
) -> None:
    start_checkout(visitor_page)
    login = checkout_form(visitor_page, "Login")
    login.get_by_label("E-mail").fill("jane@example.com")
    login.get_by_label(re.compile(r"^\s*Password")).fill("wrong")
    login.get_by_role("button", name="Login").click()

    expect(visitor_page.get_by_role("heading", name="Checkout", exact=True)).to_be_visible()
    expect(visitor_page.get_by_text("Please enter a correct username and password.")).to_be_visible()
    expect(visitor_page.get_by_role("banner").get_by_role("link", name="Login")).to_be_visible()
    visitor_page.goto("/my-orders/")
    expect(visitor_page.get_by_role("button", name="My account")).to_have_count(0)


@pytest.fixture
def voucher(tax: Tax) -> Voucher:
    """A voucher worth 5.00, valid for a month from today."""
    today = datetime.date.today()
    return Voucher.objects.create(
        number="SPRING5",
        kind_of=ABSOLUTE,
        value=5,
        tax=tax,
        active=True,
        start_date=today,
        end_date=today + datetime.timedelta(days=30),
    )


def go_to_review(page: Page) -> None:
    """Checks out the rose bush as a guest up to the last step, where a voucher can be entered."""
    start_checkout(page)
    page.get_by_role("main").get_by_role("link", name="Checkout").click()
    fill_invoice_address(page)
    page.get_by_role("button", name="Next").click()
    page.get_by_role("button", name="Next").click()
    expect(page.get_by_role("heading", name="Review and order")).to_be_visible()


def test_visitor_redeems_a_voucher(visitor_page: Page, rose_bush: Product, standard_shipping, voucher: Voucher) -> None:
    go_to_review(visitor_page)
    review = visitor_page.get_by_role("main")
    expect(review.get_by_text("Total: 17.40 EUR")).to_be_visible()

    review.get_by_role("textbox", name="Voucher code").fill("SPRING5")
    review.get_by_role("button", name="Apply").click()

    expect(review.get_by_text("The voucher is valid.")).to_be_visible()
    # 12.50 plus 4.90 shipping minus 5.00
    expect(review.get_by_text("Total: 12.40 EUR")).to_be_visible()
    review.get_by_role("button", name="Buy now").click()

    expect(visitor_page.get_by_role("heading", name="Thank you for your order!")).to_be_visible()
    order = Order.objects.get()
    assert (order.voucher_number, order.voucher_price, order.price) == ("SPRING5", Decimal("5.00"), Decimal("12.40"))
    voucher.refresh_from_db()
    assert voucher.used_amount == 1


def test_visitor_removes_a_voucher(visitor_page: Page, rose_bush: Product, standard_shipping, voucher: Voucher) -> None:
    """The remove button posts with the CSRF token: the view refuses GET."""
    go_to_review(visitor_page)
    review = visitor_page.get_by_role("main")
    review.get_by_role("textbox", name="Voucher code").fill("SPRING5")
    review.get_by_role("button", name="Apply").click()
    expect(review.get_by_text("Total: 12.40 EUR")).to_be_visible()

    review.get_by_role("button", name="Remove voucher").click()

    expect(review.get_by_text("Total: 17.40 EUR")).to_be_visible()
    expect(review.get_by_text("Your voucher code")).to_have_count(0)
    review.get_by_role("button", name="Buy now").click()
    expect(visitor_page.get_by_role("heading", name="Thank you for your order!")).to_be_visible()
    order = Order.objects.get()
    assert (order.voucher_number, order.price) == ("", Decimal("17.40"))
    voucher.refresh_from_db()
    assert voucher.used_amount == 0


def test_buying_after_emptying_the_cart_in_another_tab_places_no_order(
    visitor_page: Page, rose_bush: Product, standard_shipping
) -> None:
    go_to_review(visitor_page)
    other_tab = visitor_page.context.new_page()
    other_tab.goto("/cart/", wait_until="load")
    other_tab.get_by_role("button", name="Remove").click()
    expect(other_tab.get_by_role("link", name="Rose Bush")).to_have_count(0)

    visitor_page.get_by_role("button", name="Buy now").click()

    visitor_page.wait_for_url("**/cart/")
    expect(visitor_page.get_by_role("alert")).to_have_text("Your cart is empty, no order has been placed.")
    expect(visitor_page.get_by_role("heading", name="Your Cart is empty")).to_be_visible()
    assert Order.objects.count() == 0


def test_an_unknown_voucher_is_refused(visitor_page: Page, rose_bush: Product, standard_shipping, voucher) -> None:
    go_to_review(visitor_page)
    review = visitor_page.get_by_role("main")

    review.get_by_role("textbox", name="Voucher code").fill("WINTER5")
    review.get_by_role("button", name="Apply").click()

    expect(review.get_by_text("The voucher doesn't exist.")).to_be_visible()
    expect(review.get_by_text("Total: 17.40 EUR")).to_be_visible()
    review.get_by_role("button", name="Buy now").click()
    expect(visitor_page.get_by_role("heading", name="Thank you for your order!")).to_be_visible()
    assert (Order.objects.get().voucher_number, Order.objects.get().price) == ("", Decimal("17.40"))


def test_the_buy_button_spins_and_is_locked_while_the_order_is_sent(
    visitor_page: Page, rose_bush: Product, standard_shipping: ShippingMethod
) -> None:
    """A second click while the shop answers must not send the order twice; the spinner shows it is working."""
    start_checkout(visitor_page)
    visitor_page.get_by_role("main").get_by_role("link", name="Checkout").click()
    fill_invoice_address(visitor_page)
    visitor_page.get_by_role("button", name="Next").click()
    visitor_page.get_by_role("radio", name="Prepayment").check()
    visitor_page.get_by_role("button", name="Next").click()

    # Keep the order from going out, so the page stays as the visitor sees it while the shop is still working. The
    # listener on window runs after the theme's listener on document has reacted to the submit.
    visitor_page.evaluate("window.addEventListener('submit', (event) => event.preventDefault())")
    buy = visitor_page.get_by_role("button", name="Buy now")
    buy.click()

    expect(visitor_page.locator("#loading-spinner")).to_be_visible()
    expect(buy).to_be_disabled()
