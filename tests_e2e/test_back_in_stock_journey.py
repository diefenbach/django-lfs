"""A visitor asks to be told when a product that is not deliverable is back: the form on the product page answers in
place (product.js), the button on the page of the confirmation mail's link confirms, and saving the product
deliverable sends the one back-in-stock mail and marks the subscription as notified."""

import re

from django.core import mail
from playwright.sync_api import Page, expect

from lfs.catalog.models import BackInStockSubscription, Product

NOTE = "Only for this notification, confirmed by e-mail."


def test_a_visitor_subscribes_confirms_and_gets_the_mail_when_the_product_is_back(
    visitor_page: Page, rose_bush: Product
) -> None:
    Product.objects.filter(pk=rose_bush.pk).update(deliverable=False)

    visitor_page.goto("/product/rose-bush/")
    expect(visitor_page.get_by_role("button", name="Add to cart")).to_have_count(0)
    visitor_page.get_by_label("Get an e-mail when this product is deliverable again").fill("jane@example.com")
    visitor_page.get_by_role("button", name="Notify me").click()

    expect(visitor_page.get_by_role("status")).to_have_text(re.compile("Please check your inbox"))
    # Only the answer is left of the form: the note that a link to confirm comes first is past.
    expect(visitor_page.get_by_label("Get an e-mail when this product is deliverable again")).to_have_count(0)
    expect(visitor_page.get_by_text(NOTE)).to_have_count(0)
    assert visitor_page.url.endswith("/product/rose-bush/")  # answered in place, no page load
    assert [message.to for message in mail.outbox] == [["jane@example.com"]]

    confirm_url = re.search(r"https?://\S+/back-in-stock/confirm/\S+/", mail.outbox[0].body)[0]
    visitor_page.goto(confirm_url)
    assert BackInStockSubscription.objects.get().confirmed is None  # opening the link confirms nothing
    visitor_page.get_by_role("button", name="Confirm").click()
    expect(visitor_page.get_by_role("heading", name="Thank you")).to_be_visible()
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

    field.fill("jane@example")  # the browser takes it, the shop refuses it: the form and its note stay for a retry
    field.press("Enter")
    expect(visitor_page.get_by_role("status")).to_have_text("Please enter a valid e-mail address.")
    expect(field).to_be_visible()
    expect(visitor_page.get_by_text(NOTE)).to_be_visible()
    assert not BackInStockSubscription.objects.exists()

    field.fill("jane@example.com")
    field.press("Enter")
    expect(visitor_page.get_by_role("status")).to_have_text(re.compile("Please check your inbox"))
    assert BackInStockSubscription.objects.filter(email="jane@example.com").exists()
