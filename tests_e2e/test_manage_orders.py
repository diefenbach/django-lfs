"""A shop manager works on an order: changes its state, which mails the customer and shows in the customer's
account, and sends the order confirmation again."""

import pytest
from django.contrib.auth.models import User
from django.core import mail
from playwright.sync_api import Dialog, Locator, Page, expect

from lfs.addresses.models import Address
from lfs.core.models import Country, Shop
from lfs.order.models import Order, OrderItem
from lfs.order.settings import PAID, SENT
from tests_e2e.test_account_journey import log_in


@pytest.fixture
def order(shop: Shop) -> Order:
    """A submitted order of the customer jane@example.com (password "Secret-pass-42") for a rose bush."""
    user = User.objects.create_user(username="jane", email="jane@example.com", password="Secret-pass-42")
    address = Address.objects.create(
        firstname="Jane",
        lastname="Doe",
        line1="Garden Way 1",
        zip_code="10115",
        city="Berlin",
        country=Country.objects.get(code="de"),
        email="jane@example.com",
    )
    order = Order.objects.create(
        number="20824",  # differs from the ID, which the management does not show
        user=user,
        invoice_address=address,
        shipping_address=address,
        customer_firstname="Jane",
        customer_lastname="Doe",
        customer_email="jane@example.com",
        price=17.40,
    )
    OrderItem.objects.create(
        order=order, product_name="Rose Bush", product_amount=1, product_price_gross=12.5, price_gross=12.5
    )
    return order


def change_state(page: Page, order: Order, state: str) -> None:
    """Sets the order's state on its page in the management interface."""
    page.goto(f"/manage/order/{order.id}/")
    # The state field has no label; it is the only select field next to the "Change" button.
    page.get_by_role("main").get_by_role("combobox").select_option(label=state)
    page.get_by_role("button", name="Change").click()
    expect(page.get_by_text("Order state has been changed.")).to_be_visible()


def test_marking_an_order_as_sent_mails_the_customer_and_shows_in_the_account(
    manager_page: Page, visitor_page: Page, order: Order
) -> None:
    change_state(manager_page, order, "Sent")

    expect(manager_page.get_by_role("row", name="State: Sent")).to_be_visible()
    order.refresh_from_db()
    assert order.state == SENT
    assert [(m.to, m.subject) for m in mail.outbox] == [(["jane@example.com"], "Your order has been sent")]

    log_in(visitor_page, "jane@example.com", "Secret-pass-42")
    visitor_page.goto("/my-orders/")
    # Each order is a link to it that names its state.
    expect(visitor_page.get_by_role("main").get_by_role("link").filter(has_text="Sent")).to_be_visible()


def test_marking_an_order_as_paid_mails_the_customer(manager_page: Page, order: Order) -> None:
    change_state(manager_page, order, "Paid")

    order.refresh_from_db()
    assert order.state == PAID
    assert [(m.to, m.subject) for m in mail.outbox] == [(["jane@example.com"], "Your order has been paid.")]


def test_other_states_send_no_mail(manager_page: Page, order: Order) -> None:
    change_state(manager_page, order, "Prepared")

    expect(manager_page.get_by_role("row", name="State: Prepared")).to_be_visible()
    assert mail.outbox == []


def open_resend_modal(page: Page, order: Order) -> tuple[Locator, list[Dialog]]:
    """Clicks "Resend Order" on the order's page; returns the confirmation modal and the native dialogs that opened."""
    dialogs: list[Dialog] = []
    page.on("dialog", lambda dialog: (dialogs.append(dialog), dialog.dismiss()))
    page.goto(f"/manage/order/{order.id}/")
    page.get_by_role("button", name="Resend Order").click()
    modal = page.locator("#lfs-modal-lg")
    expect(modal.get_by_text("The order mail for order number 20824 is sent again to:")).to_be_visible()
    return modal, dialogs


def test_manager_sends_the_order_confirmation_again(manager_page: Page, order: Order) -> None:
    modal, dialogs = open_resend_modal(manager_page, order)
    expect(modal.get_by_text("jane@example.com")).to_be_visible()
    assert mail.outbox == []

    modal.get_by_role("button", name="Send again").click()

    expect(manager_page.get_by_text("Order has been sent.")).to_be_visible()
    assert [m.to for m in mail.outbox] == [["jane@example.com"]]
    assert "Rose Bush" in mail.outbox[0].body
    assert dialogs == []


def test_the_confirmation_is_not_sent_again_when_the_manager_cancels(manager_page: Page, order: Order) -> None:
    modal, dialogs = open_resend_modal(manager_page, order)

    modal.get_by_role("button", name="Cancel").click()

    expect(modal).to_be_hidden()
    assert mail.outbox == []
    assert dialogs == []
