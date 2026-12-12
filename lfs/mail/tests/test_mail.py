"""The shop's mails: order received, sent and paid to the customer with a copy to the shop, the welcome mail of a
new customer, the note about a new review to the shop, the thank-you to the reviewer, and what happens when the mail
server fails."""

import logging
import re
from pathlib import Path

import pytest
from django.contrib.auth.models import AnonymousUser, User
from django.contrib.contenttypes.models import ContentType
from django.contrib.sessions.backends.db import SessionStore
from django.core import mail
from django.core.mail.backends.base import BaseEmailBackend
from django.test import RequestFactory
from django.urls import reverse
from reviews.models import Review

from lfs.addresses.models import Address
from lfs.catalog.models import Product
from lfs.core.templatetags.lfs_tags import currency
from lfs.core.signals import customer_added, order_paid, order_sent, order_submitted
from lfs.order.models import Order, OrderItem
from reviews.signals import review_added

pytestmark = pytest.mark.django_db

THEME = Path(__file__).resolve().parents[2] / "theme"


class FailingBackend(BaseEmailBackend):
    """A mail server that is down; like Django's SMTP backend it raises unless told to fail silently."""

    def send_messages(self, email_messages):
        if not self.fail_silently:
            raise ConnectionRefusedError("mail server down")
        return 0


@pytest.fixture(autouse=True)
def shop(shop):
    """The default shop, sending from and notifying fixed addresses."""
    shop.from_email = "shop@example.com"
    shop.notification_emails = "owner@example.com, staff@example.com"
    shop.save()
    return shop


@pytest.fixture
def order():
    address = Address.objects.create(firstname="Jane", lastname="Doe", email="jane@example.com")
    return Order.objects.create(
        customer_email="jane@example.com", invoice_address=address, shipping_address=address, price=42.0
    )


def request_():
    request = RequestFactory().get("/")
    request.user = AnonymousUser()
    request.session = SessionStore()
    return request


@pytest.mark.parametrize(
    "signal, subject",
    [(order_sent, "has been sent"), (order_paid, "has been paid")],
)
def test_order_sent_and_paid_go_to_the_customer_with_a_copy_to_the_shop(order, signal, subject):
    signal.send(sender=order, request=request_())

    [message] = mail.outbox
    assert subject in message.subject
    assert (message.from_email, message.to, message.bcc) == (
        "shop@example.com",
        ["jane@example.com"],
        ["owner@example.com", "staff@example.com"],
    )
    assert message.alternatives[0][1] == "text/html"


def test_order_received_goes_to_the_customer_unless_switched_off(order, settings):
    order_submitted.send(sender=order, request=request_())
    assert [m.to for m in mail.outbox] == [["jane@example.com"]]
    assert "has been received" in mail.outbox[0].subject

    mail.outbox.clear()
    settings.LFS_SEND_ORDER_MAIL_ON_CHECKOUT = False
    order_submitted.send(sender=order, request=request_())
    assert mail.outbox == []


def test_a_new_customer_gets_a_welcome_mail():
    user = User.objects.create_user(username="joe@example.com", email="joe@example.com", password="x")

    customer_added.send(sender=user)

    [message] = mail.outbox
    assert message.to == ["joe@example.com"]
    assert message.subject.strip()


def test_a_new_review_is_reported_to_the_shop():
    spade = Product.objects.create(name="Spade", slug="spade", active=True)
    review = Review.objects.create(
        content_type=ContentType.objects.get_for_model(spade),
        content_id=spade.id,
        user_name="Joe",
        user_email="joe@example.com",
        comment="Sturdy",
        score=5,
    )

    review_added.send(sender=review)

    [message] = [m for m in mail.outbox if m.to == ["owner@example.com", "staff@example.com"]]
    assert "Spade" in message.body
    assert 'href="https://example.com/product/spade/"' in html_of(message)


def shop_mail() -> "mail.EmailMultiAlternatives":
    """The one mail of the outbox that goes to the shop's notification addresses."""
    [message] = [m for m in mail.outbox if m.to == ["owner@example.com", "staff@example.com"]]
    return message


def test_the_text_part_of_the_review_mail_links_the_product_with_the_site_domain(client):
    spade = Product.objects.create(name="Spade", slug="spade", active=True)

    write_review(client, spade)

    assert "(https://example.com/product/spade/)" in shop_mail().body


def test_the_review_mail_links_a_review_that_needs_approval_in_the_management(client, settings):
    """A moderated review is inactive until the owner approves it on its page in the management."""
    settings.REVIEWS_IS_MODERATED = True
    spade = Product.objects.create(name="Spade", slug="spade", active=True)

    write_review(client, spade)

    url = "https://example.com" + reverse("lfs_manage_review", args=[Review.objects.get().id])
    message = shop_mail()
    assert f"Approve review:\n{url}" in message.body
    assert f'<a href="{url}" style="color:' in html_of(message)
    assert "Approve review</a>" in html_of(message)


def test_the_review_mail_has_no_management_link_if_the_review_is_published_at_once(client, settings):
    settings.REVIEWS_IS_MODERATED = False
    spade = Product.objects.create(name="Spade", slug="spade", active=True)

    write_review(client, spade)

    path = reverse("lfs_manage_review", args=[Review.objects.get().id])
    message = shop_mail()
    for part in (message.body, html_of(message)):
        assert path not in part
        assert "Approve review" not in part


def test_a_german_shop_asks_to_approve_a_moderated_review_in_german(client, settings):
    settings.LANGUAGE_CODE = "de"
    settings.REVIEWS_IS_MODERATED = True
    spade = Product.objects.create(name="Spade", slug="spade", active=True)

    write_review(client, spade)

    assert "Bewertung freischalten" in shop_mail().body
    assert "Bewertung freischalten" in html_of(shop_mail())


def test_a_failing_mail_server_is_logged_and_does_not_stop_the_order(order, settings, caplog):
    settings.EMAIL_BACKEND = "lfs.mail.tests.test_mail.FailingBackend"

    with caplog.at_level(logging.ERROR, logger="lfs.mail.utils"):
        order_sent.send(sender=order, request=request_())

    [record] = caplog.records
    assert "jane@example.com" in record.getMessage()
    assert record.exc_info[0] is ConnectionRefusedError


def html_of(message) -> str:
    [(html, mimetype)] = message.alternatives
    assert mimetype == "text/html"
    return html


def theme_accent() -> str:
    """The accent colour as a shop sets it in the theme's SCSS source."""
    scss = (THEME / "static/lfs_theme/scss/_colors.scss").read_text()
    return re.search(r"^\$theme-primary:\s*(#[0-9a-fA-F]+)", scss, re.MULTILINE).group(1)


def test_order_received_html_mail_lists_items_and_totals_in_the_theme_accent(order, shop):
    """Catches a layout that drops items, the voucher or the total, and a generated colour file that is out of date
    with _colors.scss (the build was not run after changing the colours)."""
    OrderItem.objects.create(order=order, product_name="Garden spade", product_sku="SP-1", price_gross=30.0)
    OrderItem.objects.create(order=order, product_name="Rake", product_sku="RA-1", price_gross=17.0)
    order.voucher_number = "SUMMER"
    order.voucher_price = 5.0
    order.save()

    order_submitted.send(sender=order, request=request_())

    html = html_of(mail.outbox[0])
    assert theme_accent() in html
    assert shop.name in html
    for text in ["Garden spade", "Rake", "SUMMER", currency(30.0), currency(17.0), currency(5.0), currency(42.0)]:
        assert text in html


@pytest.mark.parametrize("signal", [order_submitted, order_sent, order_paid])
def test_order_mails_take_their_colours_from_the_generated_colour_file(order, signal, settings, tmp_path):
    """Catches colours written into the templates by hand: a shop that rebuilds its colours would still get the
    default ones in its mails."""
    folder = tmp_path / "lfs" / "mail"
    folder.mkdir(parents=True)
    (folder / "mail_colors.css").write_text(
        ":root{--primary: #123456;--dark: #222222;--muted: #333333;--sand: #444444;--surface: #555555;"
        "--border: #666666}"
    )
    settings.TEMPLATES = [{**settings.TEMPLATES[0], "DIRS": [str(tmp_path), *settings.TEMPLATES[0]["DIRS"]]}]

    signal.send(sender=order, request=request_())

    html = html_of(mail.outbox[0])
    assert "#123456" in html and "#444444" in html
    assert theme_accent() not in html


def test_welcome_and_review_mails_use_the_shop_layout(shop):
    """Catches a mail left out of the shared layout: it would go out unstyled, without the shop's name on top."""
    user = User.objects.create_user(username="joe@example.com", email="joe@example.com", password="x")
    spade = Product.objects.create(name="Spade", slug="spade", active=True)
    review = Review.objects.create(
        content_type=ContentType.objects.get_for_model(spade), content_id=spade.id, user_name="Joe", score=5
    )

    customer_added.send(sender=user)
    review_added.send(sender=review)

    welcome, review_mail = (html_of(message) for message in mail.outbox)
    assert "joe@example.com" in welcome
    assert "Spade" in review_mail
    for html in (welcome, review_mail):
        assert theme_accent() in html
        assert shop.name in html


# Plain-text parts are text, not HTML: a "&" or "'" a customer or the shop typed must arrive as typed there, while the
# HTML part still escapes it.

NAME = "Tom & Jerry's"
ESCAPED = "Tom &amp; Jerry&#x27;s"


def assert_text_unescaped_and_html_escaped(message) -> None:
    """The text part (and the subject) show NAME as typed; the HTML part shows it escaped, never as markup."""
    assert NAME in message.body
    assert "&amp;" not in message.body and "&#x27;" not in message.body
    assert "&amp;" not in message.subject and "&#x27;" not in message.subject
    html = html_of(message)
    assert ESCAPED in html
    assert NAME not in html


@pytest.mark.parametrize("signal", [order_submitted, order_sent, order_paid])
def test_order_mails_show_names_unescaped_in_the_text_part(order, shop, signal):
    """Covers the greeting, the order details with the address and the item, and the footer with the shop name."""
    shop.name = NAME
    shop.save()
    order.customer_firstname = NAME
    order.save()
    order.invoice_address.firstname = NAME
    order.invoice_address.save()
    OrderItem.objects.create(order=order, product_name=NAME, price_gross=42.0)

    signal.send(sender=order, request=request_())

    [message] = mail.outbox
    assert_text_unescaped_and_html_escaped(message)
    assert f"Dear {NAME} " in message.body
    assert f"{NAME} Doe" in message.body  # the address
    assert f"Name: {NAME}" in message.body  # the item
    assert f"sent automatically from {NAME}" in message.body  # the footer


def test_welcome_mail_shows_the_shop_name_unescaped_in_subject_and_text_part(shop):
    shop.name = NAME
    shop.save()
    user = User.objects.create_user(username="joe@example.com", email="joe@example.com", password="x")

    customer_added.send(sender=user)

    [message] = mail.outbox
    assert_text_unescaped_and_html_escaped(message)
    assert NAME in message.subject


def test_review_mail_shows_the_review_unescaped_in_the_text_part():
    spade = Product.objects.create(name="Spade", slug="spade", active=True)
    review = Review.objects.create(
        content_type=ContentType.objects.get_for_model(spade), content_id=spade.id, user_name=NAME, score=5
    )

    review_added.send(sender=review)

    [message] = mail.outbox
    assert_text_unescaped_and_html_escaped(message)


# The thank-you mail to who wrote a review, sent when the review form is saved.


def write_review(client, product: Product, **fields: str):
    """Send the review form for ``product`` as a visitor does, with ``fields`` (user_name, user_email, ...)."""
    content_type_id = ContentType.objects.get_for_model(Product).id
    form = {"score": "5.0", "comment": "Sturdy", "content_type_id": content_type_id, "content_id": product.id} | fields
    return client.post(reverse("reviews_add", args=[content_type_id, product.id]), form)


def thanks_mails() -> list:
    """The mails of the outbox that do not go to the shop's notification addresses."""
    return [m for m in mail.outbox if m.to != ["owner@example.com", "staff@example.com"]]


@pytest.fixture
def spade():
    return Product.objects.create(name="Spade", slug="spade", active=True)


def test_who_writes_a_review_with_an_email_address_is_thanked_from_the_shop_address(client, spade):
    write_review(client, spade, user_name="Joe", user_email="joe@example.com")

    [message] = thanks_mails()
    assert message.to == ["joe@example.com"]
    assert message.from_email == "shop@example.com"
    assert message.subject == "Thank you for your review of Spade"
    assert "Hello Joe," in message.body
    assert "https://example.com/product/spade/" in message.body
    assert 'href="https://example.com/product/spade/"' in html_of(message)
    assert "after we have checked it" not in message.body


def test_the_thank_you_says_a_moderated_review_appears_after_a_check(client, spade, settings):
    settings.REVIEWS_IS_MODERATED = True

    write_review(client, spade, user_email="joe@example.com")

    [message] = thanks_mails()
    assert "Your review will appear on the product page after we have checked it." in message.body
    assert "after we have checked it" in html_of(message)


def test_a_customer_who_is_logged_in_is_thanked_at_the_address_of_the_account(client, spade):
    """The form leaves the e-mail field empty for customers; the review takes the address from the account."""
    user = User.objects.create_user(username="joe", email="joe@example.com", password="x")
    client.force_login(user)

    write_review(client, spade)

    [message] = thanks_mails()
    assert message.to == ["joe@example.com"]


def test_a_failing_mail_server_is_logged_and_the_review_is_still_saved(client, spade, settings, caplog):
    settings.EMAIL_BACKEND = "lfs.mail.tests.test_mail.FailingBackend"

    with caplog.at_level(logging.ERROR, logger="lfs.mail.utils"):
        response = write_review(client, spade, user_email="joe@example.com")

    assert response["Location"] == reverse("reviews_thank_you")
    assert Review.objects.count() == 1
    [_, record] = caplog.records
    assert "joe@example.com" in record.getMessage()
    assert record.exc_info[0] is ConnectionRefusedError


def test_the_thank_you_uses_the_shop_layout_and_shows_names_unescaped_in_the_text_part(client, shop):
    shop.name = NAME
    shop.save()
    product = Product.objects.create(name=NAME, slug="tom-and-jerry", active=True)

    write_review(client, product, user_name=NAME, user_email="joe@example.com")

    [message] = thanks_mails()
    assert_text_unescaped_and_html_escaped(message)
    assert message.subject == f"Thank you for your review of {NAME}"
    assert theme_accent() in html_of(message)


def test_a_german_shop_thanks_in_german(client, spade, settings):
    settings.LANGUAGE_CODE = "de"
    settings.REVIEWS_IS_MODERATED = True

    write_review(client, spade, user_name="Joe", user_email="joe@example.com")

    [message] = thanks_mails()
    assert message.subject == "Vielen Dank für Ihre Bewertung von Spade"
    assert "Hallo Joe," in message.body
    assert "dass Sie sich die Zeit genommen haben, Spade zu bewerten" in message.body
    assert "sobald wir sie geprüft haben" in message.body
    assert "Zum Produkt" in html_of(message)
