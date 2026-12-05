"""The theme's pages of lfs-paypal for a cancelled or failed payment: in the shop's language, with the ways back into
the checkout as buttons."""

import pytest
from django.contrib.auth.models import AnonymousUser
from django.contrib.sessions.middleware import SessionMiddleware
from django.core.management import call_command
from django.template.loader import render_to_string
from django.test import RequestFactory
from django.urls import reverse
from django.utils import translation


@pytest.fixture
def shop(db):
    call_command("loaddata", "lfs_shop.xml", verbosity=0)


@pytest.mark.parametrize(
    "template, heading",
    [
        ("lfs_paypal/payment_error.html", "Die Zahlung hat nicht geklappt"),
        ("lfs_paypal/payment_cancelled.html", "Zahlung abgebrochen"),
    ],
)
def test_the_paypal_pages_lead_back_into_the_checkout_in_german(shop, template, heading):
    # Rendered directly: the released lfs-paypal has no URL for the error page yet.
    request = RequestFactory().get("/")
    SessionMiddleware(lambda request: None).process_request(request)
    request.user = AnonymousUser()
    with translation.override("de"):
        html = render_to_string(template, request=request)

    assert heading in html
    assert f'href="{reverse("lfs_checkout_check_and_pay")}" class="btn btn-primary"' in html
    assert f'href="{reverse("lfs_checkout_payment_and_shipping")}" class="btn btn-outline-primary"' in html
