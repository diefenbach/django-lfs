"""The contact form's URLs end with a slash like every other LFS URL; the old ones without it keep working."""

import pytest
from django.test import Client

from lfs.contact.tests.test_contact_form import later, message, shown_start

pytestmark = pytest.mark.django_db


def test_contact_form_is_at_contact_slash(client: Client, shop) -> None:
    response = client.get("/contact/")

    assert 'name="message"' in response.content.decode()


@pytest.mark.parametrize("old, new", [("/contact", "/contact/"), ("/contact-form-sent", "/contact-form-sent/")])
def test_old_url_without_slash_redirects_permanently(client: Client, shop, old: str, new: str) -> None:
    response = client.get(old)

    assert response.status_code == 301
    assert response["Location"] == new


def test_sent_message_leads_to_the_sent_page(client: Client, shop, mocker) -> None:
    shop.notification_emails = "shop@example.invalid"
    shop.save()
    started = shown_start(client)
    later(mocker, 5)

    response = client.post("/contact/", message(started=started))

    assert response["Location"] == "/contact-form-sent/"
    assert "Thank you for your message." in client.get(response["Location"]).content.decode()
