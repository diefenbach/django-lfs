"""A customer who forgot the password sets a new one through the link in an e-mail."""

import re

from django.core import mail
from playwright.sync_api import Page, expect

from lfs.customer.models import Customer
from tests_e2e.test_account_journey import log_in


def request_reset(page: Page, email: str) -> None:
    """Asks for a password reset through the link on the login page."""
    page.goto("/login/")
    page.get_by_role("link", name="Forgot password?").click()
    page.get_by_role("textbox", name="Email").fill(email)
    page.get_by_role("button", name="Reset my password").click()
    expect(page.get_by_role("heading", name="Password reset successful")).to_be_visible()


def reset_link_path() -> str:
    """The path of the reset link in the last mail; the link names the site's domain, not the test server."""
    return re.search(r"https?://[^/\s]+(/password-reset-confirm/\S+)", mail.outbox[-1].body).group(1)


def set_new_password(page: Page, password: str) -> None:
    """Enters the new password twice on the page the reset link opens."""
    # The two fields have no label in the default theme.
    page.locator('input[name="new_password1"]').fill(password)
    page.locator('input[name="new_password2"]').fill(password)
    page.get_by_role("button", name="Change my password").click()


def test_customer_sets_a_new_password_through_the_mailed_link(visitor_page: Page, customer: Customer) -> None:
    request_reset(visitor_page, "jane@example.com")

    assert [m.to for m in mail.outbox] == [["jane@example.com"]]
    visitor_page.goto(reset_link_path())
    set_new_password(visitor_page, "Fresh-pass-31")
    expect(visitor_page).to_have_url(re.compile(r"/password-reset-complete/$"))

    log_in(visitor_page, "jane@example.com", "Secret-pass-42")
    expect(visitor_page.get_by_text("Please enter a correct username and password.")).to_be_visible()
    log_in(visitor_page, "jane@example.com", "Fresh-pass-31")
    expect(visitor_page.get_by_role("button", name="My account")).to_be_visible()


def test_the_link_works_only_once(visitor_page: Page, customer: Customer) -> None:
    request_reset(visitor_page, "jane@example.com")
    path = reset_link_path()
    visitor_page.goto(path)
    set_new_password(visitor_page, "Fresh-pass-31")
    expect(visitor_page).to_have_url(re.compile(r"/password-reset-complete/$"))

    visitor_page.goto(path)

    expect(visitor_page.locator('input[name="new_password1"]')).to_have_count(0)
    customer.user.refresh_from_db()
    assert customer.user.check_password("Fresh-pass-31")


def test_an_unknown_address_gets_the_same_answer_and_no_mail(visitor_page: Page, customer: Customer) -> None:
    """The answer must not tell whether an address belongs to a customer."""
    request_reset(visitor_page, "nobody@example.com")

    assert mail.outbox == []
