"""The contact form mails a visitor's message to the shop and keeps bots out without a captcha: a honeypot field and a
signed start time (as the registration). A refused submission sends no mail, shows an error asking to try again and is
logged without personal data. A shop replaces the form with the setting LFS_CONTACT_FORM."""

import logging
import re
import time

import pytest
from django import forms
from django.core import mail, signing
from django.test import Client
from django.urls import reverse
from django.utils import translation

from lfs.catalog.models import Product
from lfs.contact.forms import ContactForm
from lfs.core.models import Shop

pytestmark = pytest.mark.django_db

EMAIL = "visitor@example.invalid"
REFUSED = "Your message could not be sent. Please try again."
NOT_DELIVERED = "Your message could not be sent. Please contact us another way."


class PhoneContactForm(ContactForm):
    """A shop's own contact form, as hoehne-contact-form has: the standard one plus a required phone number."""

    phone = forms.CharField(label="Phone")


@pytest.fixture(autouse=True)
def contact_shop(shop: Shop) -> Shop:
    """The default shop, with an address that gets the contact mails and the address it sends its mails from."""
    shop.notification_emails = "shop@example.invalid"
    shop.from_email = "noreply@shop.example.invalid"
    shop.save()
    return shop


def shown_start(client: Client) -> str:
    """Opens the contact form like a visitor and returns the start time it carries in the hidden field."""
    html = client.get(reverse("lfs_contact_form")).content.decode()
    match = re.search(r'<input[^>]*name="started"[^>]*>', html)
    assert match, "the contact form has no hidden start time"
    return re.search(r'value="([^"]+)"', match.group(0)).group(1)


def later(mocker, seconds: float) -> None:
    """Moves the clock ``seconds`` ahead, as if the visitor took that long to fill in the form."""
    mocker.patch("time.time", return_value=time.time() + seconds)


def message(**fields: str) -> dict[str, str]:
    """A filled-in contact form, with ``fields`` added or replaced."""
    return {"name": "Jane Visitor", "email": EMAIL, "message": "Do you ship to Austria?", **fields}


def test_a_person_s_message_is_mailed_to_the_shop_without_the_protection_fields(client: Client, mocker) -> None:
    started = shown_start(client)
    later(mocker, 5)

    response = client.post(reverse("lfs_contact_form"), message(started=started, **{"lfs-check": ""}))

    assert response["Location"] == reverse("lfs_contact_form_sent")
    assert len(mail.outbox) == 1
    sent = mail.outbox[0]
    assert sent.to == ["shop@example.invalid"]
    # From the shop, so that the shop's mail server and the receiver's SPF/DMARC accept it; answering goes to the
    # visitor.
    assert sent.from_email == "noreply@shop.example.invalid"
    assert sent.reply_to == [EMAIL]
    assert sent.subject == "[LFS contact form] New message"
    html = sent.alternatives[0][0]
    assert "Do you ship to Austria?" in html
    assert "Jane Visitor" in html
    assert started not in html
    assert "Started" not in html
    assert "Project-Id-Version" not in html  # what gettext("") of the honeypot's empty label would print


def test_invalid_input_is_refused_without_mail(client: Client, mocker) -> None:
    started = shown_start(client)
    later(mocker, 5)

    response = client.post(reverse("lfs_contact_form"), message(started=started, email="not-an-address", message=""))

    assert response.status_code == 200
    assert set(response.context["form"].errors) == {"email", "message"}
    assert mail.outbox == []


def test_filled_honeypot_is_refused(client: Client, mocker, caplog: pytest.LogCaptureFixture) -> None:
    started = shown_start(client)
    later(mocker, 5)

    with caplog.at_level(logging.WARNING):
        response = client.post(reverse("lfs_contact_form"), message(started=started, **{"lfs-check": "spam"}))

    assert response.status_code == 200
    assert REFUSED in response.content.decode()
    assert mail.outbox == []
    assert "honeypot filled" in caplog.text
    assert EMAIL not in caplog.text


def test_missing_start_time_is_refused(client: Client, caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.WARNING):
        response = client.post(reverse("lfs_contact_form"), message())

    assert REFUSED in response.content.decode()
    assert mail.outbox == []
    assert "start time missing or forged" in caplog.text
    assert EMAIL not in caplog.text


@pytest.mark.parametrize(
    "started",
    [
        "1700000000.0",
        signing.dumps(time.time() - 60, salt="lfs.customer.register-form-start"),  # the registration's start time
    ],
    ids=["unsigned", "other-salt"],
)
def test_forged_start_time_is_refused(client: Client, started: str, caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.WARNING):
        response = client.post(reverse("lfs_contact_form"), message(started=started))

    assert REFUSED in response.content.decode()
    assert mail.outbox == []
    assert "start time missing or forged" in caplog.text


def test_message_sent_too_fast_is_refused(client: Client, caplog: pytest.LogCaptureFixture) -> None:
    started = shown_start(client)

    with caplog.at_level(logging.WARNING):
        response = client.post(reverse("lfs_contact_form"), message(started=started))

    assert REFUSED in response.content.decode()
    assert mail.outbox == []
    assert "s after the form was shown" in caplog.text
    assert EMAIL not in caplog.text


def test_refusal_and_mail_subject_are_in_german(client: Client, mocker) -> None:
    with translation.override("de"):
        refused = client.post(reverse("lfs_contact_form"), message())
        started = shown_start(client)
        later(mocker, 5)
        client.post(reverse("lfs_contact_form"), message(started=started))

    assert "Ihre Nachricht konnte nicht gesendet werden. Bitte versuchen Sie es erneut." in refused.content.decode()
    assert mail.outbox[0].subject == "[LFS Kontaktform] Neue Nachricht"


def test_asking_for_a_product_prefills_the_subject(client: Client, mocker) -> None:
    product = Product.objects.create(name="Jägerzaun", slug="jaegerzaun", sku="JZ-1", active=True)
    response = client.get(reverse("lfs_contact_form"), {"product_id": product.id})
    started = shown_start(client)
    later(mocker, 5)

    assert response.context["form"].initial["subject"] == "Availability of 'Jägerzaun' (JZ-1)"
    client.post(reverse("lfs_contact_form"), message(started=started, subject="Availability of 'Jägerzaun' (JZ-1)"))
    assert mail.outbox[0].subject == "[LFS contact form] Availability of 'Jägerzaun' (JZ-1)"


def test_the_shops_own_form_is_used_and_protected_too(client: Client, mocker, settings) -> None:
    settings.LFS_CONTACT_FORM = f"{__name__}.PhoneContactForm"
    started = shown_start(client)
    later(mocker, 5)

    without_phone = client.post(reverse("lfs_contact_form"), message(started=started))
    assert "phone" in without_phone.context["form"].errors
    refused = client.post(reverse("lfs_contact_form"), message(started=started, phone="0123", **{"lfs-check": "x"}))
    assert REFUSED in refused.content.decode()
    assert mail.outbox == []

    client.post(reverse("lfs_contact_form"), message(started=started, phone="0123 456"))
    assert len(mail.outbox) == 1
    assert "0123 456" in mail.outbox[0].alternatives[0][0]


def test_line_breaks_in_the_subject_do_not_reach_the_mail_header(client: Client, mocker) -> None:
    """The hidden subject comes from the visitor; a line break in it made Django refuse the mail with a server error."""
    started = shown_start(client)
    later(mocker, 5)

    response = client.post(
        reverse("lfs_contact_form"), message(started=started, subject="Hello\r\nBcc: other@example.invalid\nthere")
    )

    assert response["Location"] == reverse("lfs_contact_form_sent")
    sent = mail.outbox[0]
    assert sent.subject == "[LFS contact form] Hello Bcc: other@example.invalid there"
    assert sent.bcc == []
    assert "other@example.invalid" not in sent.recipients()


class UnlabeledContactForm(ContactForm):
    """A shop's own contact form whose extra field has no label, which Django allows."""

    phone_number = forms.CharField()


class OrderNumberContactForm(ContactForm):
    """A shop's own contact form with a label in sentence case."""

    order_number = forms.CharField(label="Order number (if any)", required=False)


def test_a_field_of_the_shops_own_form_without_a_label_is_mailed_under_its_name(
    client: Client, mocker, settings
) -> None:
    settings.LFS_CONTACT_FORM = f"{__name__}.UnlabeledContactForm"
    started = shown_start(client)
    later(mocker, 5)

    response = client.post(reverse("lfs_contact_form"), message(started=started, phone_number="0123 456"))

    assert response["Location"] == reverse("lfs_contact_form_sent")
    html = mail.outbox[0].alternatives[0][0]
    assert "Phone number" in html
    assert "0123 456" in html


def test_labels_are_mailed_as_the_form_writes_them(client: Client, mocker, settings) -> None:
    """The labels used to be title-cased: "Order number (if any)" arrived as "Order Number (If Any)"."""
    settings.LFS_CONTACT_FORM = f"{__name__}.OrderNumberContactForm"
    started = shown_start(client)
    later(mocker, 5)

    client.post(reverse("lfs_contact_form"), message(started=started, order_number="1"))

    assert "Order number (if any)" in mail.outbox[0].alternatives[0][0]


def test_a_start_time_older_than_a_day_is_refused(client: Client, mocker, caplog: pytest.LogCaptureFixture) -> None:
    """A bot that loaded the form once could replay its signed start time forever."""
    started = shown_start(client)
    later(mocker, 24 * 60 * 60 + 1)

    with caplog.at_level(logging.WARNING):
        response = client.post(reverse("lfs_contact_form"), message(started=started))

    assert REFUSED in response.content.decode()
    assert mail.outbox == []
    assert "start time expired" in caplog.text
    assert EMAIL not in caplog.text


def test_a_person_who_took_almost_a_day_can_still_send(client: Client, mocker) -> None:
    started = shown_start(client)
    later(mocker, 23 * 60 * 60)

    response = client.post(reverse("lfs_contact_form"), message(started=started))

    assert response["Location"] == reverse("lfs_contact_form_sent")
    assert len(mail.outbox) == 1


def test_without_a_notification_address_the_visitor_is_told_and_the_error_is_logged(
    client: Client, mocker, contact_shop: Shop, caplog: pytest.LogCaptureFixture
) -> None:
    """The message used to be dropped silently while the visitor saw "sent"."""
    contact_shop.notification_emails = ""
    contact_shop.save()
    started = shown_start(client)
    later(mocker, 5)

    with caplog.at_level(logging.ERROR, logger="lfs.contact.utils"):
        response = client.post(reverse("lfs_contact_form"), message(started=started))

    assert response.status_code == 200
    assert NOT_DELIVERED in response.content.decode()
    # The visitor keeps what they wrote.
    assert "Do you ship to Austria?" in response.content.decode()
    assert mail.outbox == []
    assert [r.getMessage() for r in caplog.records] == [
        "Contact form message not sent: the shop has no notification e-mail address"
    ]
    assert EMAIL not in caplog.text
