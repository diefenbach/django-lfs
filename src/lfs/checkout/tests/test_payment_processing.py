"""Paying in the last checkout step: without a payment module, with a module that creates the order before the
payment (PayPal-like, order first) or after it, and sending the form a second time once the cart is gone."""

import pytest
from django.contrib.messages import get_messages
from django.core import mail
from django.shortcuts import redirect
from django.urls import reverse

from lfs.cart.models import Cart
from lfs.order.models import Order
from lfs.order.settings import SUBMITTED
from lfs.payment.models import PaymentMethod
from lfs.payment.settings import PM_ORDER_ACCEPTED, PM_ORDER_IMMEDIATELY
from lfs.plugins import PaymentMethodProcessor

URL = reverse("lfs_checkout_check_and_pay")
PROCESSED = []


class OrderFirstProcessor(PaymentMethodProcessor):
    """Creates the order before the payment and sends the customer to the provider."""

    def get_create_order_time(self):
        return PM_ORDER_IMMEDIATELY

    def process(self):
        PROCESSED.append(("order", self.order.pk))
        return redirect("https://pay.example/order/%s" % self.order.pk)


class CartFirstProcessor(PaymentMethodProcessor):
    """Is paid for the cart; the order is created after the payment was accepted."""

    def get_create_order_time(self):
        return PM_ORDER_ACCEPTED

    def process(self):
        PROCESSED.append(("cart", self.cart.pk))
        return redirect("https://pay.example/cart/%s" % self.cart.pk)


@pytest.fixture(autouse=True)
def processed():
    PROCESSED.clear()


def pay_with(customer, module):
    method = PaymentMethod.objects.create(name="Provider", active=True, module=module)
    customer.selected_payment_method = method
    customer.save()


def test_without_module_the_order_is_placed_and_the_customer_thanked(customer_client, customer):
    response = customer_client.post(URL)

    assert response["Location"] == reverse("lfs_thank_you")
    assert Order.objects.get().state == SUBMITTED


def test_a_module_paid_after_the_order_gets_the_order_and_sends_the_customer_on(customer_client, customer):
    pay_with(customer, "lfs.checkout.tests.test_payment_processing.OrderFirstProcessor")

    response = customer_client.post(URL)

    order = Order.objects.get()
    assert PROCESSED == [("order", order.pk)]
    assert response["Location"] == "https://pay.example/order/%s" % order.pk
    assert [m.to for m in mail.outbox] == [["joe@example.com"]]


def test_a_module_paid_before_the_order_gets_the_cart_and_no_order_is_placed(customer_client, customer):
    pay_with(customer, "lfs.checkout.tests.test_payment_processing.CartFirstProcessor")
    cart = Cart.objects.get(user=customer.user)

    response = customer_client.post(URL)

    assert PROCESSED == [("cart", cart.pk)]
    assert response["Location"] == "https://pay.example/cart/%s" % cart.pk
    assert not Order.objects.exists()


@pytest.mark.parametrize("module", ["", "lfs.checkout.tests.test_payment_processing.OrderFirstProcessor"])
def test_sending_the_form_again_after_the_order_places_no_second_order(customer_client, customer, module):
    if module:
        pay_with(customer, module)
    customer_client.post(URL)
    mail.outbox.clear()

    response = customer_client.post(URL)

    assert response["Location"] == reverse("lfs_thank_you")
    # The message about an empty cart is only for an emptied cart.
    assert list(get_messages(response.wsgi_request)) == []
    assert Order.objects.count() == 1
    assert mail.outbox == []
