"""Sending the rating mails on the management's rating mails page: the form sends with htmx, the button is busy while
it runs, and the result and the updated list replace the page's main part in place, without a page load."""

import datetime

from django.core import mail
from django.urls import reverse
from django.utils import timezone
from playwright.sync_api import Page, Route, expect

from lfs.addresses.models import Address
from lfs.core.models import Shop
from lfs.marketing.models import OrderRatingMail
from lfs.order.models import Order
from lfs.order.settings import CLOSED


def closed(email: str, days_ago: int) -> Order:
    address = Address.objects.create()
    o = Order.objects.create(invoice_address=address, shipping_address=address, customer_email=email, state=CLOSED)
    Order.objects.filter(pk=o.pk).update(state_modified=timezone.now() - datetime.timedelta(days=days_ago))
    return o


def test_sending_shows_the_busy_button_and_then_the_result_in_place(manager_page: Page, shop: Shop) -> None:
    Shop.objects.filter(pk=shop.pk).update(from_email="shop@example.com", notification_emails="owner@example.com")
    due = closed("due@example.com", days_ago=20)
    closed("soon@example.com", days_ago=3)
    held: list[Route] = []
    manager_page.route(f"**{reverse('lfs_send_rating_mails')}", lambda route: held.append(route))

    manager_page.goto(reverse("lfs_manage_rating_mails"))
    manager_page.evaluate("window.notReloaded = true")
    manager_page.get_by_label("Test").uncheck()
    send = manager_page.locator("#rating-mails-send")
    busy = send.get_by_text("Sending…")
    expect(send.get_by_text("Send rating mails (1)")).to_be_visible()
    expect(busy).to_be_hidden()
    send.click()

    expect(send).to_be_disabled()  # busy while the mails go out
    expect(busy).to_be_visible()
    held[0].continue_()

    expect(manager_page.get_by_text("Rating mails sent to 1 customers.")).to_be_visible()
    expect(send.get_by_text("Send rating mails (0)")).to_be_visible()
    expect(busy).to_be_hidden()
    expect(send).to_be_disabled()  # nothing left to send
    expect(manager_page.locator("#rating-mails-main tbody").last.get_by_role("row")).to_have_count(1)  # soon@ waits
    assert manager_page.evaluate("window.notReloaded") is True
    assert [m.to for m in mail.outbox] == [["due@example.com"]]
    assert list(OrderRatingMail.objects.values_list("order_id", flat=True)) == [due.pk]
