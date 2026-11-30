"""Buying in the shop: as a guest (the manager then finds the order in the management interface), after
registering during checkout, as a customer who logs in, and with a voucher."""

import datetime
import re
import time

import pytest
from django.contrib.auth.models import User
from django.core import mail
from playwright.sync_api import Page, expect

from lfs.addresses.models import Address
from lfs.catalog.models import Product
from lfs.core.models import Country
from lfs.customer.models import Customer
from lfs.order.models import Order
from lfs.shipping.models import ShippingMethod
from lfs.tax.models import Tax
from lfs.voucher.models import Voucher
from lfs.voucher.settings import ABSOLUTE


@pytest.fixture
def rose_bush(tax: Tax) -> Product:
    """An active product that costs 12.50 (gross)."""
    return Product.objects.create(name="Rose Bush", slug="rose-bush", sku="rose", price=12.5, tax=tax, active=True)


@pytest.fixture
def standard_shipping(tax: Tax) -> ShippingMethod:
    """The only shipping method, for 4.90 (gross)."""
    return ShippingMethod.objects.create(name="Standard", active=True, price=4.9, tax=tax)


@pytest.fixture
def customer(rose_bush: Product) -> Customer:
    """A registered customer, jane@example.com with password "Secret-pass-42", with a saved invoice address."""
    user = User.objects.create_user(username="jane", email="jane@example.com", password="Secret-pass-42")
    address = Address.objects.create(
        firstname="Jane",
        lastname="Doe",
        line1="Garden Way 1",
        zip_code="10115",
        city="Berlin",
        country=Country.objects.get(code="de"),
        phone="030 1234",
        email="jane@example.com",
    )
    return Customer.objects.create(user=user, selected_invoice_address=address, selected_shipping_address=address)


def start_checkout(page: Page) -> None:
    """Puts the rose bush into the cart and opens the checkout, which first offers login, registration or buying
    as a guest."""
    page.goto("/product/rose-bush/")
    page.get_by_role("button", name="Add to cart").click()
    page.get_by_role("link", name="Cart").click()
    page.get_by_role("link", name="Checkout").click()
    expect(page.get_by_role("heading", name="Please select!")).to_be_visible()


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
    # 2 x 12.50 plus 4.90 shipping
    expect(visitor_page.get_by_text("Total: 29.90 EUR")).to_be_visible()

    visitor_page.get_by_role("link", name="Checkout").click()
    visitor_page.get_by_role("main").get_by_role("link", name="Checkout").click()
    fill_invoice_address(visitor_page)
    visitor_page.get_by_role("button", name="Next").click()

    visitor_page.get_by_role("radio", name="Prepayment").check()
    visitor_page.get_by_role("button", name="Next").click()

    review = visitor_page.get_by_role("main")
    expect(review.get_by_text("Jane Doe Garden Way 1 10115 Berlin").first).to_be_visible()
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
    expect(visitor_page.get_by_role("heading", name="Thank you!")).to_be_visible()

    visitor_page.get_by_role("link", name="Cart").click()
    expect(visitor_page.get_by_role("link", name="Rose Bush")).to_have_count(0)


def test_visitor_registers_during_checkout_and_orders(
    visitor_page: Page, rose_bush: Product, standard_shipping, mocker
) -> None:
    start_checkout(visitor_page)
    register = checkout_form(visitor_page, "Register")
    register.get_by_label("E-mail:").fill("jane@example.com")
    register.get_by_label("Password:", exact=True).fill("Secret-pass-42")
    register.get_by_label("Confirm password:").fill("Secret-pass-42")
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

    expect(visitor_page.get_by_role("heading", name="Thank you!")).to_be_visible()
    user = User.objects.get(email="jane@example.com")
    assert user.check_password("Secret-pass-42")
    assert Order.objects.get().user == user


def test_customer_logs_in_during_checkout_and_finds_the_order_in_the_account(
    visitor_page: Page, customer: Customer, standard_shipping
) -> None:
    start_checkout(visitor_page)
    login = checkout_form(visitor_page, "Login")
    login.get_by_label("E-mail:").fill("jane@example.com")
    login.get_by_label("Password:").fill("Secret-pass-42")
    login.get_by_role("button", name="Login").click()

    expect(visitor_page.get_by_role("heading", name="Enter addresses")).to_be_visible()
    main = visitor_page.get_by_role("main")
    expect(main.get_by_role("textbox", name="Firstname")).to_have_value("Jane")
    expect(main.get_by_role("textbox", name="City")).to_have_value("Berlin")
    main.get_by_role("button", name="Next").click()
    visitor_page.get_by_role("button", name="Next").click()
    visitor_page.get_by_role("button", name="Buy now").click()
    expect(visitor_page.get_by_role("heading", name="Thank you!")).to_be_visible()

    order = Order.objects.get()
    assert order.user == customer.user
    visitor_page.goto("/my-orders/")
    # 12.50 plus 4.90 shipping
    expect(visitor_page.get_by_role("row", name=re.compile(r"^1 .* 17\.40 EUR Submitted$"))).to_be_visible()


def test_login_with_wrong_password_is_refused(visitor_page: Page, customer: Customer, standard_shipping) -> None:
    start_checkout(visitor_page)
    login = checkout_form(visitor_page, "Login")
    login.get_by_label("E-mail:").fill("jane@example.com")
    login.get_by_label("Password:").fill("wrong")
    login.get_by_role("button", name="Login").click()

    expect(visitor_page.get_by_role("heading", name="Please select!")).to_be_visible()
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

    expect(visitor_page.get_by_role("heading", name="Thank you!")).to_be_visible()
    order = Order.objects.get()
    assert (order.voucher_number, order.voucher_price, order.price) == ("SPRING5", 5.0, pytest.approx(12.40))
    voucher.refresh_from_db()
    assert voucher.used_amount == 1


def test_an_unknown_voucher_is_refused(visitor_page: Page, rose_bush: Product, standard_shipping, voucher) -> None:
    go_to_review(visitor_page)
    review = visitor_page.get_by_role("main")

    review.get_by_role("textbox", name="Voucher code").fill("WINTER5")
    review.get_by_role("button", name="Apply").click()

    expect(review.get_by_text("The voucher doesn't exist.")).to_be_visible()
    expect(review.get_by_text("Total: 17.40 EUR")).to_be_visible()
    review.get_by_role("button", name="Buy now").click()
    expect(visitor_page.get_by_role("heading", name="Thank you!")).to_be_visible()
    assert (Order.objects.get().voucher_number, Order.objects.get().price) == ("", pytest.approx(17.40))
