"""The "Different shipping address" checkbox (no_shipping) of the checkout: when it is ticked, the order goes to the
shipping address and the shipping methods follow the shipping country; when it is not, both follow the invoice
address."""

import pytest
from django.urls import reverse

from lfs.customer.models import Customer
from lfs.order.models import Order
from lfs.payment.settings import BY_INVOICE

from .test_checkout import address_data

pytestmark = pytest.mark.django_db


def test_the_one_page_checkout_ships_to_the_different_shipping_address(customer_client):
    data = (
        address_data("invoice", firstname="Bob")
        | address_data("shipping", firstname="Alice", city="Munich", code="80331")
        | {"no_shipping": "on", "payment_method": BY_INVOICE}
    )

    customer_client.post(reverse("lfs_checkout"), data)

    order = Order.objects.get()
    assert (order.invoice_address.firstname, order.shipping_address.firstname) == ("Bob", "Alice")
    assert order.shipping_address.city == "Munich"


def test_the_checkout_in_steps_ships_to_the_different_shipping_address(customer_client):
    addresses = address_data("invoice", firstname="Bob") | address_data("shipping", firstname="Alice", city="Munich")
    customer_client.post(reverse("lfs_checkout_addresses"), addresses | {"no_shipping": "on"})

    customer_client.post(reverse("lfs_checkout_check_and_pay"))

    order = Order.objects.get()
    assert (order.invoice_address.firstname, order.shipping_address.firstname) == ("Bob", "Alice")


def test_the_shipping_methods_follow_the_country_of_a_different_shipping_address(customer_client, customer):
    customer_client.post(
        reverse("lfs_changed_checkout"), {"no_shipping": "on", "invoice-country": "de", "shipping-country": "at"}
    )

    customer = Customer.objects.get(pk=customer.pk)
    assert customer.selected_country.code == "at"
    assert customer.selected_shipping_address.country.code == "at"


def test_without_a_different_shipping_address_the_invoice_country_counts(customer_client, customer):
    customer_client.post(reverse("lfs_changed_checkout"), {"invoice-country": "at", "shipping-country": "de"})

    customer = Customer.objects.get(pk=customer.pk)
    assert customer.selected_country.code == "at"
    assert customer.selected_shipping_address.country.code == "at"
