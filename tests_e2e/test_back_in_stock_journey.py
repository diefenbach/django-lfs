"""A visitor asks to be told when a product that is not deliverable is back: the form on the product page answers in
place (product.js), the page of the confirmation mail's link confirms by itself (back_in_stock.js), and saving the product
deliverable sends the one back-in-stock mail and marks the subscription as notified."""

import re

from django.core import mail
from playwright.sync_api import Page, Route, expect

from lfs.catalog.models import BackInStockSubscription, Product


def test_a_visitor_subscribes_confirms_and_gets_the_mail_when_the_product_is_back(
    visitor_page: Page, rose_bush: Product
) -> None:
    Product.objects.filter(pk=rose_bush.pk).update(deliverable=False)

    visitor_page.goto("/product/rose-bush/")
    expect(visitor_page.get_by_role("button", name="Add to cart")).to_have_count(0)
    visitor_page.get_by_label("Get an e-mail when this product is deliverable again").fill("jane@example.com")
    visitor_page.get_by_role("button", name="Notify me").click()

    expect(visitor_page.get_by_role("status")).to_have_text(re.compile("Please check your inbox"))
    expect(visitor_page.get_by_role("status").locator(".bi-check-circle-fill")).to_be_visible()
    # Only the answer is left of the form.
    expect(visitor_page.get_by_label("Get an e-mail when this product is deliverable again")).to_have_count(0)
    assert visitor_page.url.endswith("/product/rose-bush/")  # answered in place, no page load
    assert [message.to for message in mail.outbox] == [["jane@example.com"]]

    confirm_url = re.search(r"https?://\S+/back-in-stock/confirm/\S+/", mail.outbox[0].body)[0]
    visitor_page.goto(confirm_url)  # with JavaScript the page confirms by itself, without a click
    expect(visitor_page.get_by_role("heading", name="Thank you")).to_be_visible()
    expect(visitor_page.get_by_role("button", name="Confirm")).to_have_count(0)
    assert BackInStockSubscription.objects.get().confirmed is not None

    rose_bush.refresh_from_db()
    rose_bush.deliverable = True
    rose_bush.save()

    assert [message.subject for message in mail.outbox[1:]] == ["Rose Bush is deliverable again"]
    assert BackInStockSubscription.objects.get().notified is not None


def test_an_invalid_address_is_answered_in_place_and_can_be_corrected(visitor_page: Page, rose_bush: Product) -> None:
    Product.objects.filter(pk=rose_bush.pk).update(deliverable=False)

    visitor_page.goto("/product/rose-bush/")
    field = visitor_page.get_by_label("Get an e-mail when this product is deliverable again")
    field.fill("jane@")
    field.press("Enter")

    # The browser's own check stops it before it is sent; nothing is stored.
    expect(field).to_be_visible()
    assert not BackInStockSubscription.objects.exists()

    field.fill("jane@example")  # the browser takes it, the shop refuses it: the form stays for a retry
    field.press("Enter")
    expect(visitor_page.get_by_role("status")).to_have_text("Please enter a valid e-mail address.")
    expect(visitor_page.get_by_role("status").locator(".bi-exclamation-circle-fill")).to_be_visible()
    expect(field).to_be_visible()
    assert not BackInStockSubscription.objects.exists()

    field.fill("jane@example.com")
    field.press("Enter")
    expect(visitor_page.get_by_role("status")).to_have_text(re.compile("Please check your inbox"))
    assert BackInStockSubscription.objects.filter(email="jane@example.com").exists()


def test_the_confirm_page_says_when_confirming_failed_and_tries_again(visitor_page: Page, rose_bush: Product) -> None:
    subscription = BackInStockSubscription.objects.create(product=rose_bush, email="jane@example.com")
    url = f"/back-in-stock/confirm/{subscription.token}/"
    failures = [1]

    def fail_once(route: Route) -> None:
        if route.request.method == "POST" and failures:
            failures.pop()
            route.fulfill(status=500)
        else:
            route.continue_()

    visitor_page.route(f"**{url}", fail_once)
    visitor_page.goto(url)

    expect(visitor_page.get_by_role("heading", name="That did not work")).to_be_visible()
    assert BackInStockSubscription.objects.get().confirmed is None
    expect(visitor_page.get_by_role("link", name="Cancel the notification")).to_be_hidden()

    visitor_page.get_by_role("button", name="Try again").click()

    expect(visitor_page.get_by_role("heading", name="Thank you")).to_be_visible()
    expect(visitor_page.get_by_role("button", name="Try again")).to_be_hidden()
    assert BackInStockSubscription.objects.get().confirmed is not None


def test_pressing_enter_twice_subscribes_once(visitor_page: Page, rose_bush: Product) -> None:
    Product.objects.filter(pk=rose_bush.pk).update(deliverable=False)
    visitor_page.goto("/product/rose-bush/")
    held: list[Route] = []
    visitor_page.route("**/back-in-stock/subscribe/", lambda route: held.append(route))
    field = visitor_page.get_by_label("Get an e-mail when this product is deliverable again")
    field.fill("jane@example.com")

    with visitor_page.expect_request("**/back-in-stock/subscribe/"):
        field.press("Enter")
    field.press("Enter")
    visitor_page.wait_for_timeout(300)  # time for a second request, if one is sent
    for route in held:
        route.continue_()

    expect(visitor_page.get_by_role("status")).to_have_text(re.compile("Please check your inbox"))
    assert len(held) == 1
    assert len(mail.outbox) == 1
