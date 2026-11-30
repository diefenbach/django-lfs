"""A registered customer manages their account: addresses, e-mail address and password."""

import re

import pytest
from django.contrib.auth.models import User
from playwright.sync_api import Page, expect

from lfs.addresses.models import Address
from lfs.customer.models import Customer


@pytest.fixture
def customer(shop) -> Customer:
    """jane@example.com with the password "Secret-pass-42" and one address for invoice and shipping."""
    from lfs.core.models import Country

    user = User.objects.create_user(username="jane", email="jane@example.com", password="Secret-pass-42")
    invoice = Address.objects.create(
        firstname="Jane",
        lastname="Doe",
        line1="Garden Way 1",
        zip_code="10115",
        city="Berlin",
        country=Country.objects.get(code="de"),
        phone="030 1234",
        email="jane@example.com",
    )
    shipping = Address.objects.create(
        firstname="Jane",
        lastname="Doe",
        line1="Garden Way 1",
        zip_code="10115",
        city="Berlin",
        country=Country.objects.get(code="de"),
    )
    return Customer.objects.create(user=user, selected_invoice_address=invoice, selected_shipping_address=shipping)


def submit(page: Page, button: str) -> None:
    """Clicks a form's submit button and waits until the page it leads to has loaded, so that the next step does
    not race the request."""
    with page.expect_navigation():
        page.get_by_role("main").get_by_role("button", name=button).click()


def log_in(page: Page, email: str, password: str) -> None:
    """Logs in on the login page, which also offers to register."""
    page.goto("/login/")
    form = page.get_by_role("main").locator("form").filter(has=page.get_by_role("button", name="Login"))
    form.get_by_label("E-Mail").fill(email)
    form.get_by_label("Password").fill(password)
    submit(page, "Login")


def log_out(page: Page) -> None:
    """Logs out through the account menu in the header."""
    page.get_by_role("button", name="My account").click()
    page.get_by_role("link", name="Logout").click()
    expect(page.get_by_role("banner").get_by_role("link", name="Login")).to_be_visible()


def test_customer_changes_the_shipping_address(visitor_page: Page, customer: Customer) -> None:
    log_in(visitor_page, "jane@example.com", "Secret-pass-42")
    visitor_page.goto("/my-addresses/")
    # Invoice and shipping address stand side by side with the same labels; the shipping address comes second.
    main = visitor_page.get_by_role("main")
    main.get_by_role("textbox", name="Street").nth(1).fill("Harbour Road 7")
    main.get_by_role("textbox", name="City").nth(1).fill("Hamburg")
    main.get_by_role("textbox", name="Zip Code").nth(1).fill("20457")
    submit(visitor_page, "Save addresses")

    visitor_page.reload()
    expect(main.get_by_role("textbox", name="City").nth(1)).to_have_value("Hamburg")
    expect(main.get_by_role("textbox", name="City").nth(0)).to_have_value("Berlin")
    customer.refresh_from_db()
    shipping = customer.selected_shipping_address
    assert (shipping.line1, shipping.zip_code, shipping.city) == ("Harbour Road 7", "20457", "Hamburg")
    assert customer.selected_invoice_address.city == "Berlin"


def test_customer_changes_the_email_address_and_logs_in_with_it(visitor_page: Page, customer: Customer) -> None:
    log_in(visitor_page, "jane@example.com", "Secret-pass-42")
    visitor_page.goto("/my-email/")
    visitor_page.get_by_role("main").get_by_label("E-mail").fill("jane.doe@example.org")
    submit(visitor_page, "Save e-mail address")
    expect(visitor_page.get_by_role("main").get_by_label("E-mail")).to_have_value("jane.doe@example.org")

    log_out(visitor_page)
    log_in(visitor_page, "jane.doe@example.org", "Secret-pass-42")

    expect(visitor_page.get_by_role("button", name="My account")).to_be_visible()
    assert User.objects.get(pk=customer.user.pk).email == "jane.doe@example.org"


def test_customer_changes_the_password_and_only_the_new_one_works(visitor_page: Page, customer: Customer) -> None:
    log_in(visitor_page, "jane@example.com", "Secret-pass-42")
    visitor_page.goto("/my-password/")
    main = visitor_page.get_by_role("main")
    main.get_by_label("Old password").fill("Secret-pass-42")
    main.get_by_label("New password", exact=False).first.fill("Another-pass-77")
    main.get_by_label("New password confirmation").fill("Another-pass-77")
    submit(visitor_page, "Change password")
    # Still logged in on the same page: Django ends the session when the password changes, unless the view keeps it.
    expect(visitor_page).to_have_url(re.compile(r"/my-password/$"))
    expect(visitor_page.get_by_role("button", name="My account")).to_be_visible()

    log_out(visitor_page)
    log_in(visitor_page, "jane@example.com", "Secret-pass-42")
    expect(visitor_page.get_by_text("Please enter a correct username and password.")).to_be_visible()
    log_in(visitor_page, "jane@example.com", "Another-pass-77")
    expect(visitor_page.get_by_role("button", name="My account")).to_be_visible()


def test_a_wrong_old_password_does_not_change_the_password(visitor_page: Page, customer: Customer) -> None:
    log_in(visitor_page, "jane@example.com", "Secret-pass-42")
    visitor_page.goto("/my-password/")
    main = visitor_page.get_by_role("main")
    main.get_by_label("Old password").fill("wrong")
    main.get_by_label("New password", exact=False).first.fill("Another-pass-77")
    main.get_by_label("New password confirmation").fill("Another-pass-77")
    submit(visitor_page, "Change password")

    expect(main.get_by_text("Your old password was entered incorrectly.", exact=False)).to_be_visible()
    assert User.objects.get(pk=customer.user.pk).check_password("Secret-pass-42")
