"""Placing an order and changing the cart lock the cart (#201): the order sees one state of the cart for its total,
items, discounts, voucher and shipping, and a change from another tab waits until the order is placed.

The tests run on SQLite, which ignores row locks, so they cannot show the waiting itself; they check that every way
of changing the cart takes the lock (``lfs.cart.utils.lock_cart``) inside a transaction of its own, which is what
makes the other request wait on PostgreSQL. The waiting was verified by hand on PostgreSQL with two threads."""

from collections.abc import Callable

import pytest
from django.db import connection
from django.test import Client
from django.urls import reverse

from lfs.cart import utils as cart_utils
from lfs.cart.models import Cart, CartItem
from lfs.catalog.models import Product
from lfs.customer.models import Customer
from lfs.order.models import Order
from lfs.payment.models import PaymentMethod
from lfs.payment.settings import PRE_PAYMENT

pytestmark = pytest.mark.django_db


@pytest.fixture
def locks(mocker) -> list[bool]:
    """Record for each lock of a cart whether it was taken inside a transaction of the request (the test itself runs
    in one already)."""
    outside = len(connection.atomic_blocks)
    original = cart_utils.lock_cart
    calls: list[bool] = []

    def lock(cart: Cart) -> Cart | None:
        calls.append(len(connection.atomic_blocks) > outside)
        return original(cart)

    mocker.patch("lfs.cart.utils.lock_cart", side_effect=lock)
    return calls


def item(customer: Customer) -> CartItem:
    return CartItem.objects.get(cart__user=customer.user)


CHANGES: dict[str, Callable[[Client, Customer, Product], object]] = {
    "add to cart": lambda c, customer, product: c.post(
        reverse("lfs_add_to_cart"), {"action": "add-to-cart", "product_id": product.id}
    ),
    "add accessory": lambda c, customer, product: c.post(reverse("lfs_add_accessory_to_cart", args=[product.id])),
    "refresh": lambda c, customer, product: c.post(
        reverse("lfs_refresh_cart"), {f"amount-cart-item_{item(customer).id}": "3"}
    ),
    "delete item": lambda c, customer, product: c.post(reverse("lfs_delete_cart_item", args=[item(customer).id])),
    "set voucher": lambda c, customer, product: c.post(reverse("lfs_set_voucher"), {"voucher": "NONE"}),
    "delete voucher": lambda c, customer, product: c.post(reverse("lfs_delete_voucher")),
    "place order": lambda c, customer, product: c.post(reverse("lfs_checkout_check_and_pay")),
}


@pytest.mark.parametrize("change", CHANGES)
def test_each_change_of_the_cart_locks_it_in_a_transaction(customer_client, customer, product, locks, change):
    CHANGES[change](customer_client, customer, product)

    assert locks == [True]


def test_logging_in_locks_the_cart_the_visitors_items_go_into(client, customer, product, locks):
    CartItem.objects.create(cart=Cart.objects.create(session=client.session.session_key), product=product, amount=2)

    client.post(reverse("lfs_login"), {"action": "login", "username": "joe", "password": "bloggs"})

    assert locks == [True]
    assert CartItem.objects.get(cart__user=customer.user).amount == 3


def test_the_order_total_is_its_items_with_shipping_and_payment(customer_client, customer, product, tax):
    PaymentMethod.objects.filter(pk=PRE_PAYMENT).update(price=5, tax=tax)
    rake = Product.objects.create(name="Rake", slug="rake", price=7.5, tax=tax, active=True)
    CartItem.objects.create(cart=Cart.objects.get(user=customer.user), product=rake, amount=2)
    Customer.objects.filter(pk=customer.pk).update(selected_payment_method_id=PRE_PAYMENT)

    customer_client.post(reverse("lfs_checkout_check_and_pay"))

    order = Order.objects.get()
    items = sum(i.price_gross for i in order.items.all())
    assert order.price == pytest.approx(items + order.shipping_price + order.payment_price)
    assert order.price == pytest.approx(100 + 15 + 1 + 5)


def test_a_request_that_waited_for_the_order_finds_the_cart_gone(customer_client, customer):
    """Another tab got the cart before the order deleted it; when its lock is granted the cart is gone, which the
    views answer like a missing cart instead of changing a deleted one."""
    cart = Cart.objects.get(user=customer.user)
    customer_client.post(reverse("lfs_checkout_check_and_pay"))

    assert Order.objects.count() == 1
    assert cart_utils.lock_cart(cart) is None
