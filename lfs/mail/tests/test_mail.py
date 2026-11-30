"""The shop's mails: order received, sent and paid to the customer with a copy to the shop, the welcome mail of a
new customer, the note about a new review to the shop, and what happens when the mail server fails."""

import logging

import pytest
from django.contrib.auth.models import AnonymousUser, User
from django.contrib.contenttypes.models import ContentType
from django.contrib.sessions.backends.db import SessionStore
from django.core import mail
from django.core.cache import cache
from django.core.mail.backends.base import BaseEmailBackend
from django.core.management import call_command
from django.test import RequestFactory
from reviews.models import Review

from lfs.addresses.models import Address
from lfs.catalog.models import Product
from lfs.core.signals import customer_added, order_paid, order_sent, order_submitted
from lfs.core.utils import get_default_shop
from lfs.order.models import Order
from reviews.signals import review_added

pytestmark = pytest.mark.django_db


class FailingBackend(BaseEmailBackend):
    """A mail server that is down; like Django's SMTP backend it raises unless told to fail silently."""

    def send_messages(self, email_messages):
        if not self.fail_silently:
            raise ConnectionRefusedError("mail server down")
        return 0


@pytest.fixture(autouse=True)
def shop():
    cache.clear()
    call_command("loaddata", "lfs_shop.xml", verbosity=0)
    shop = get_default_shop()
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

    [message] = mail.outbox
    assert message.to == ["owner@example.com", "staff@example.com"]
    assert "Spade" in message.body


def test_a_failing_mail_server_is_logged_and_does_not_stop_the_order(order, settings, caplog):
    settings.EMAIL_BACKEND = "lfs.mail.tests.test_mail.FailingBackend"

    with caplog.at_level(logging.ERROR, logger="lfs.mail.utils"):
        order_sent.send(sender=order, request=request_())

    [record] = caplog.records
    assert "jane@example.com" in record.getMessage()
    assert record.exc_info[0] is ConnectionRefusedError
