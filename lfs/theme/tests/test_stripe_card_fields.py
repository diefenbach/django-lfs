"""The card fields of lfs-stripe: when the card is declined, the visitor finds the way to another payment method."""

from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import translation


def test_a_declined_card_offers_another_payment_method_in_german():
    with translation.override("de"):
        html = render_to_string("lfs_theme/addons/stripe_card_fields.html")

    assert f'href="{reverse("lfs_checkout_payment_and_shipping")}"' in html
    assert "Andere Zahlungsart wählen" in html
