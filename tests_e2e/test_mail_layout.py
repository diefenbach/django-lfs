"""The HTML order mail on a narrow phone: it must fit 320 px with its inline styles alone, because Gmail and Outlook
drop or limit the <style> block."""

import re

from django.contrib.auth.models import AnonymousUser
from django.contrib.sessions.backends.db import SessionStore
from django.core import mail
from django.test import RequestFactory
from django.utils import translation
from playwright.sync_api import Browser

from lfs.addresses.models import Address
from lfs.core.models import Shop
from lfs.core.signals import order_submitted
from lfs.order.models import Order, OrderItem

PHONE_WIDTH = 320


def test_order_mail_fits_a_narrow_phone_without_its_style_block(browser: Browser, shop: Shop) -> None:
    """Catches tables whose columns, fixed widths or unbreakable values (a long e-mail address or order number) push
    the mail wider than the phone, so the reader has to scroll sideways."""
    email = "jane.doe.with.a.long.address@example-gardening-company.com"
    address = Address.objects.create(
        firstname="Jane", lastname="Doe", line1="Lindenstraße 12", zip_code="10115", city="Berlin", email=email
    )
    order = Order.objects.create(
        number="2026-12-05-0000012345",
        customer_firstname="Jane",
        customer_lastname="Doe",
        customer_email=email,
        invoice_address=address,
        shipping_address=address,
        price=1234.56,
        tax=197.11,
        voucher_number="SUMMER-SALE-2026",
        voucher_price=10.0,
    )
    OrderItem.objects.create(
        order=order,
        product_name="Garden spade with an oak handle",
        product_sku="SP-100-OAK-LONG",
        product_amount=12,
        product_price_gross=99.90,
        price_gross=1198.80,
    )
    request = RequestFactory().get("/")
    request.user = AnonymousUser()
    request.session = SessionStore()

    with translation.override("de"):  # German compound words make the longest unbreakable headings
        order_submitted.send(sender=order, request=request)

    html = re.sub(r"<style.*?</style>", "", mail.outbox[0].alternatives[0][0], flags=re.DOTALL)
    page = browser.new_page(viewport={"width": PHONE_WIDTH, "height": 800})
    page.set_content(html)
    assert page.evaluate("document.documentElement.scrollWidth") <= PHONE_WIDTH
    page.close()
