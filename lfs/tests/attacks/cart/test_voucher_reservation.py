"""Vouchers with a usage limit and payment modules that are paid before the order is created (like PayPal or Stripe):
check and pay reserves the voucher before sending the customer to the provider, so another customer cannot take the
last use meanwhile, and the order created after the payment always gets the voucher the customer paid with."""

import datetime

import pytest
from django.contrib.auth.models import User
from django.contrib.messages import get_messages
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from lfs.cart.models import Cart, CartItem
from lfs.catalog.models import Product
from lfs.customer.models import Customer
from lfs.order.models import Order
from lfs.order.utils import add_order
from lfs.payment.models import PaymentMethod
from lfs.payment.settings import BY_INVOICE, PM_ORDER_ACCEPTED
from lfs.plugins import PaymentMethodProcessor
from lfs.shipping.models import ShippingMethod
from lfs.tests.attacks.cart.conftest import address
from lfs.tests.attacks.cart.test_voucher_attacks import FULL_PRICE, set_voucher, used_amount, voucher
from lfs.voucher.models import RESERVATION_MINUTES, VoucherReservation
from lfs.voucher.settings import MESSAGES
from lfs.voucher.utils import release_voucher_reservation, reserve_voucher

pytestmark = [pytest.mark.django_db]

URL = reverse("lfs_checkout_check_and_pay")
PROVIDER = "https://pay.example/cart"
USED_UP = "The voucher has been used up meanwhile, please check your order."


class PaidFirstProcessor(PaymentMethodProcessor):
    """Is paid for the cart at the provider; the order is created after the payment, like PayPal or Stripe."""

    def get_create_order_time(self) -> int:
        return PM_ORDER_ACCEPTED

    def process(self) -> HttpResponse:
        return redirect(PROVIDER)


@pytest.fixture
def paid_first(shop) -> PaymentMethod:
    return PaymentMethod.objects.create(
        name="Provider", active=True, module="lfs.tests.attacks.cart.test_voucher_reservation.PaidFirstProcessor"
    )


@pytest.fixture
def ann(product: Product, standard_shipping: ShippingMethod) -> Client:
    """A second registered customer "ann" with addresses and the product in the cart, logged in."""
    user = User.objects.create_user(username="ann", password="secret", email="ann@example.com")
    Customer.objects.create(
        user=user,
        selected_shipping_method=standard_shipping,
        selected_payment_method=PaymentMethod.objects.get(pk=BY_INVOICE),
        selected_invoice_address=address("de", firstname="Ann", email="ann@example.com", phone="030 1"),
        selected_shipping_address=address("de", firstname="Ann"),
    )
    CartItem.objects.create(cart=Cart.objects.create(user=user), product=product, amount=1)
    client = Client()
    client.login(username="ann", password="secret")
    return client


def pay_with(client: Client, method: PaymentMethod) -> None:
    customer = Customer.objects.get(user=client.session["_auth_user_id"])
    customer.selected_payment_method = method
    customer.save()


def start_payment(client: Client) -> HttpResponse:
    """Send check and pay, as the customer does before being sent to the provider."""
    return client.post(URL)


def order_after_payment(response: HttpResponse) -> Order:
    """Create the order once the provider confirmed the payment, as the add-ons do with the customer's request."""
    return add_order(response.wsgi_request)


def messages_of(response: HttpResponse) -> list[str]:
    return [str(m) for m in get_messages(response.wsgi_request)]


def expire_reservations() -> None:
    VoucherReservation.objects.update(created=timezone.now() - datetime.timedelta(minutes=RESERVATION_MINUTES + 1))


@pytest.fixture
def joe(customer_client: Client, customer: Customer) -> Client:
    return customer_client


class TestReservingBeforePayment:
    def test_the_customer_paying_first_gets_the_last_use_and_the_other_is_refused_before_paying(
        self, joe, ann, paid_first
    ):
        voucher(limit=1)
        for client in (joe, ann):
            assert set_voucher(client, "TEN")["is_valid_voucher"] is True
            pay_with(client, paid_first)

        joes_payment = start_payment(joe)
        anns_payment = start_payment(ann)

        assert joes_payment["Location"] == PROVIDER
        assert anns_payment["Location"] == URL
        assert messages_of(anns_payment) == [USED_UP]
        assert used_amount() == 0

        order = order_after_payment(joes_payment)

        assert (order.price, order.voucher_number, order.voucher_price) == pytest.approx((FULL_PRICE - 10, "TEN", 10))
        assert used_amount() == 1
        assert not VoucherReservation.objects.exists()

    def test_the_refused_customer_sees_the_order_without_the_voucher_and_can_pay_the_full_price(
        self, joe, ann, paid_first
    ):
        voucher(limit=1)
        for client in (joe, ann):
            set_voucher(client, "TEN")
            pay_with(client, paid_first)
        start_payment(joe)
        start_payment(ann)

        page = ann.get(URL)
        anns_payment = start_payment(ann)
        order = order_after_payment(anns_payment)

        assert page.context["display_voucher"] is False
        assert anns_payment["Location"] == PROVIDER
        assert (order.price, order.voucher_price) == pytest.approx((FULL_PRICE, 0))
        assert used_amount() == 0

    def test_starting_the_payment_twice_keeps_one_reservation(self, joe, ann, paid_first):
        voucher(limit=1)
        for client in (joe, ann):
            set_voucher(client, "TEN")
            pay_with(client, paid_first)

        start_payment(joe)
        joes_payment = start_payment(joe)
        anns_payment = start_payment(ann)

        assert joes_payment["Location"] == PROVIDER
        assert VoucherReservation.objects.count() == 1
        assert anns_payment["Location"] == URL

    def test_a_voucher_with_uses_left_is_reserved_by_several_customers(self, joe, ann, paid_first):
        voucher(limit=3, used_amount=1)
        for client in (joe, ann):
            set_voucher(client, "TEN")
            pay_with(client, paid_first)

        payments = [start_payment(joe), start_payment(ann)]
        for payment in payments:
            order_after_payment(payment)

        assert [p["Location"] for p in payments] == [PROVIDER, PROVIDER]
        assert used_amount() == 3

    def test_a_voucher_without_limit_is_never_refused(self, joe, ann, paid_first):
        voucher(limit=0, used_amount=7)
        for client in (joe, ann):
            set_voucher(client, "TEN")
            pay_with(client, paid_first)

        payments = [start_payment(joe), start_payment(ann)]
        orders = [order_after_payment(payment) for payment in payments]

        assert [p["Location"] for p in payments] == [PROVIDER, PROVIDER]
        assert [o.voucher_price for o in orders] == pytest.approx([10, 10])
        assert used_amount() == 9
        assert not VoucherReservation.objects.exists()


class TestExpiredReservations:
    def test_an_expired_reservation_lets_another_customer_reserve(self, joe, ann, paid_first):
        voucher(limit=1)
        for client in (joe, ann):
            set_voucher(client, "TEN")
            pay_with(client, paid_first)
        start_payment(joe)
        expire_reservations()

        anns_payment = start_payment(ann)

        assert anns_payment["Location"] == PROVIDER

    def test_starting_the_payment_again_renews_the_reservation(self, joe, ann, paid_first):
        voucher(limit=1)
        for client in (joe, ann):
            set_voucher(client, "TEN")
            pay_with(client, paid_first)
        start_payment(joe)
        expire_reservations()

        start_payment(joe)
        anns_payment = start_payment(ann)

        assert anns_payment["Location"] == URL

    def test_the_customer_who_paid_after_the_reservation_expired_still_gets_the_order_with_the_voucher(
        self, joe, ann, paid_first
    ):
        """The accepted overrun: the customer has paid with the voucher, so the order must not fail because of it."""
        voucher(limit=1)
        for client in (joe, ann):
            set_voucher(client, "TEN")
            pay_with(client, paid_first)
        joes_payment = start_payment(joe)
        expire_reservations()
        order_after_payment(start_payment(ann))

        order = order_after_payment(joes_payment)

        assert (order.price, order.voucher_price) == pytest.approx((FULL_PRICE - 10, 10))
        assert used_amount() == 2
        assert not VoucherReservation.objects.exists()

    def test_a_customer_switching_to_paying_later_does_not_keep_an_expired_reservation(self, joe, ann, paid_first):
        """Only an order created after the payment ignores the limit; an order paid later gets the voucher only
        while a use is left."""
        voucher(limit=1)
        for client in (joe, ann):
            set_voucher(client, "TEN")
            pay_with(client, paid_first)
        start_payment(joe)
        expire_reservations()
        order_after_payment(start_payment(ann))

        pay_with(joe, PaymentMethod.objects.get(pk=BY_INVOICE))
        refused = start_payment(joe)
        response = start_payment(joe)

        assert refused["Location"] == URL
        assert messages_of(refused) == [USED_UP]
        assert response["Location"] == reverse("lfs_thank_you")
        joes_order = Order.objects.order_by("pk").last()
        assert (joes_order.price, joes_order.voucher_price) == pytest.approx((FULL_PRICE, 0))
        assert used_amount() == 1


class TestOrderingBeforePaymentWhileReserved:
    @pytest.mark.parametrize(
        "module",
        ["", "lfs.checkout.tests.test_payment_processing.OrderFirstProcessor"],
        ids=["no module", "order first"],
    )
    def test_another_customer_ordering_before_paying_cannot_take_a_reserved_last_use(
        self, joe, ann, paid_first, module
    ):
        voucher(limit=1)
        set_voucher(joe, "TEN")
        pay_with(joe, paid_first)
        set_voucher(ann, "TEN")
        if module:
            pay_with(ann, PaymentMethod.objects.create(name="Order first", active=True, module=module))
        start_payment(joe)

        anns_order = start_payment(ann)

        assert anns_order["Location"] == URL
        assert messages_of(anns_order) == [USED_UP]
        assert not Order.objects.exists()
        assert used_amount() == 0


class TestReleasingAReservation:
    def test_deleting_the_voucher_in_the_checkout_frees_it_for_another_customer(self, joe, ann, paid_first):
        voucher(limit=1)
        for client in (joe, ann):
            set_voucher(client, "TEN")
            pay_with(client, paid_first)
        start_payment(joe)

        joe.post(reverse("lfs_delete_voucher"))
        anns_payment = start_payment(ann)

        assert anns_payment["Location"] == PROVIDER

    def test_entering_another_voucher_frees_the_reserved_one(self, joe, ann, paid_first):
        voucher(limit=1)
        voucher(number="FIVE", value=5.0, limit=1)
        for client in (joe, ann):
            set_voucher(client, "TEN")
            pay_with(client, paid_first)
        start_payment(joe)

        assert set_voucher(joe, "FIVE")["is_valid_voucher"] is True
        anns_payment = start_payment(ann)

        assert anns_payment["Location"] == PROVIDER

    def test_a_payment_module_releases_the_reservation_when_the_customer_cancels(self, joe, ann, paid_first):
        voucher(limit=1)
        for client in (joe, ann):
            set_voucher(client, "TEN")
            pay_with(client, paid_first)
        joes_payment = start_payment(joe)

        release_voucher_reservation(joes_payment.wsgi_request)
        anns_payment = start_payment(ann)

        assert anns_payment["Location"] == PROVIDER


class TestReserveVoucher:
    """``reserve_voucher`` for payment modules that start the payment in their own view (like Stripe)."""

    def request_of(self, client: Client) -> HttpRequest:
        return client.get(reverse("lfs_cart")).wsgi_request

    def test_returns_false_when_another_customer_holds_the_last_use(self, joe, ann):
        voucher(limit=1)
        set_voucher(joe, "TEN")
        set_voucher(ann, "TEN")

        assert reserve_voucher(self.request_of(joe)) is True
        anns_request = self.request_of(ann)
        assert reserve_voucher(anns_request) is False
        anns_request.session.save()  # in a view the session middleware saves it
        assert ann.get(URL).context["display_voucher"] is False

    def test_returns_true_without_a_voucher(self, joe):
        assert reserve_voucher(self.request_of(joe)) is True
        assert not VoucherReservation.objects.exists()


class TestEnteringAVoucherReservedByAnotherCustomer:
    """A voucher whose last use another customer holds while paying at a provider is refused as used up already when
    it is entered, not only when the order is sent."""

    def test_is_refused_with_the_used_up_message_and_no_discount(self, joe, ann, paid_first):
        voucher(limit=1)
        set_voucher(joe, "TEN")
        pay_with(joe, paid_first)
        start_payment(joe)

        answer = set_voucher(ann, "TEN")
        cart = ann.get(reverse("lfs_cart"))

        assert answer["is_valid_voucher"] is False
        assert answer["message"] == str(MESSAGES[2])
        assert cart.context["display_voucher"] is False
        assert cart.context["cart_price"] == pytest.approx(100)  # the product without discount

    def test_a_discount_shown_before_the_reservation_is_withdrawn_in_the_cart(self, joe, ann, paid_first):
        voucher(limit=1)
        set_voucher(ann, "TEN")
        set_voucher(joe, "TEN")
        pay_with(joe, paid_first)
        start_payment(joe)

        cart = ann.get(reverse("lfs_cart"))

        assert cart.context["display_voucher"] is False
        assert cart.context["voucher_message"] == MESSAGES[2]

    def test_can_be_entered_once_the_reservation_expired(self, joe, ann, paid_first):
        voucher(limit=1)
        set_voucher(joe, "TEN")
        pay_with(joe, paid_first)
        start_payment(joe)
        expire_reservations()

        assert set_voucher(ann, "TEN")["is_valid_voucher"] is True

    def test_the_reserving_customer_still_gets_the_discount(self, joe, ann, paid_first):
        voucher(limit=1)
        set_voucher(joe, "TEN")
        pay_with(joe, paid_first)
        start_payment(joe)

        assert joe.get(URL).context["display_voucher"] is True

    def test_a_voucher_without_limit_is_never_refused(self, joe, ann, paid_first):
        voucher(limit=0, used_amount=7)
        set_voucher(joe, "TEN")
        pay_with(joe, paid_first)
        start_payment(joe)

        assert set_voucher(ann, "TEN")["is_valid_voucher"] is True


class TestOrderingWithAVoucherUsedUpAfterItWasShown:
    """The customer saw the discount on check and pay, then another customer took the last use before the customer
    sent the order: no order at the full price behind the customer's back, but a message and check and pay again."""

    def test_reserved_by_another_customer_meanwhile(self, joe, ann, paid_first):
        voucher(limit=1)
        set_voucher(ann, "TEN")
        assert ann.get(URL).context["display_voucher"] is True
        set_voucher(joe, "TEN")
        pay_with(joe, paid_first)
        start_payment(joe)

        anns_order = start_payment(ann)

        assert anns_order["Location"] == URL
        assert messages_of(anns_order) == [USED_UP]
        assert not Order.objects.exists()
        assert used_amount() == 0
        assert ann.get(URL).context["display_voucher"] is False

    def test_used_by_another_order_meanwhile(self, joe, ann):
        voucher(limit=1)
        set_voucher(ann, "TEN")
        assert ann.get(URL).context["display_voucher"] is True
        set_voucher(joe, "TEN")
        start_payment(joe)

        anns_order = start_payment(ann)

        assert anns_order["Location"] == URL
        assert messages_of(anns_order) == [USED_UP]
        assert Order.objects.count() == 1
        assert used_amount() == 1

    def test_the_customer_can_then_order_at_the_full_price(self, joe, ann):
        voucher(limit=1)
        set_voucher(ann, "TEN")
        set_voucher(joe, "TEN")
        start_payment(joe)
        start_payment(ann)

        anns_order = start_payment(ann)

        assert anns_order["Location"] == reverse("lfs_thank_you")
        assert Order.objects.order_by("pk").last().voucher_price == 0
