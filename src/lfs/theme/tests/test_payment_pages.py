"""When a payment does not go through, the visitor reads why in German and finds the way back into the checkout:
the pages of lfs-paypal for a cancelled or failed payment, and the card fields of lfs-stripe for a declined card."""

import re

import pytest
from django.contrib.auth.models import AnonymousUser
from django.contrib.sessions.middleware import SessionMiddleware
from django.core.management import call_command
from django.template.loader import render_to_string
from django.test import RequestFactory
from django.urls import reverse
from django.utils import translation


@pytest.mark.parametrize(
    "template, heading, reason",
    [
        (
            "lfs_paypal/payment_error.html",
            "Die Zahlung hat nicht geklappt",
            "Ihre Zahlung mit PayPal konnte nicht abgeschlossen werden.",
        ),
        ("lfs_paypal/payment_cancelled.html", "Zahlung abgebrochen", "Sie haben die Zahlung bei PayPal abgebrochen."),
    ],
)
def test_the_paypal_pages_lead_back_into_the_checkout_in_german(db, template, heading, reason):
    # Rendered directly: lfs-paypal has no URL for the error page.
    call_command("loaddata", "lfs_shop.xml", verbosity=0)
    request = RequestFactory().get("/")
    SessionMiddleware(lambda request: None).process_request(request)
    request.user = AnonymousUser()
    with translation.override("de"):
        html = render_to_string(template, request=request)

    assert re.search(rf"<title>\s*{heading} \|", html)
    assert f'<h1 class="mt-3 mb-3">{heading}</h1>' in html
    assert reason in html
    assert "Ihre Bestellung ist noch nicht abgeschickt, Ihr Warenkorb bleibt erhalten." in html
    assert f'<a href="{reverse("lfs_checkout_check_and_pay")}" class="btn btn-primary">' in html
    assert f'<a href="{reverse("lfs_checkout_payment_and_shipping")}" class="btn btn-outline-primary">' in html


def test_a_declined_card_offers_another_payment_method_in_german():
    with translation.override("de"):
        html = render_to_string("lfs_theme/addons/stripe_card_fields.html")

    assert f'href="{reverse("lfs_checkout_payment_and_shipping")}"' in html
    assert "Andere Zahlungsart wählen" in html
