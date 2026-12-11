"""Attacks with vouchers through the real views (set and delete voucher in the checkout, the cart's voucher check,
check and pay): vouchers that are expired, not yet valid, inactive, used up, or need a larger cart, a voucher
applied twice or used by two customers at once, and a voucher that becomes invalid between entering it and
ordering. Each test asserts the voucher's use count and the price of the order."""

import datetime

import pytest
from django.contrib.messages import get_messages
from django.db import connection
from django.test import Client
from django.urls import reverse

from lfs.cart.models import Cart
from lfs.customer.models import Customer
from lfs.order.models import Order
from lfs.payment.models import PaymentMethod
from lfs.voucher.models import Voucher
from lfs.voucher.settings import ABSOLUTE, PERCENTAGE

pytestmark = [pytest.mark.django_db]

TODAY = datetime.date.today()
DAY = datetime.timedelta(days=1)

FULL_PRICE = 101  # the product (100) and standard shipping (1)


def voucher(**fields) -> Voucher:
    """Create a voucher "TEN" worth 10, valid from yesterday to tomorrow, usable once."""
    values = {"number": "TEN", "kind_of": ABSOLUTE, "value": 10.0, "start_date": TODAY - DAY, "end_date": TODAY + DAY}
    values.update(fields)
    return Voucher.objects.create(**values)


def set_voucher(client: Client, number: str) -> dict:
    """Enter the voucher number in the checkout, as its voucher form does, and return the JSON answer."""
    return client.post(reverse("lfs_set_voucher"), {"voucher": number}).json()


def place_order(client: Client, **data: str) -> object:
    return client.post(reverse("lfs_checkout_check_and_pay"), data)


def used_amount(number: str = "TEN") -> int:
    return Voucher.objects.get(number=number).used_amount


class TestVouchersThatCannotBeRedeemed:
    @pytest.mark.parametrize(
        "fields",
        [
            {"end_date": TODAY - DAY},
            {"start_date": TODAY + DAY},
            {"active": False},
            {"limit": 1, "used_amount": 1},
            {"limit": 3, "used_amount": 5},
            {"effective_from": 150},
        ],
        ids=["expired", "not yet valid", "inactive", "used up", "used more often than allowed", "cart below minimum"],
    )
    def test_an_attacker_entering_a_voucher_that_cannot_be_redeemed_pays_the_full_price(self, customer_client, fields):
        v = voucher(**fields)

        answer = set_voucher(customer_client, "TEN")
        place_order(customer_client)

        assert answer["is_valid_voucher"] is False
        order = Order.objects.get()
        assert (order.price, order.voucher_price) == pytest.approx((FULL_PRICE, 0))
        assert not order.voucher_number
        assert used_amount() == v.used_amount

    @pytest.mark.parametrize(
        "change",
        [{"end_date": TODAY - DAY}, {"active": False}, {"effective_from": 150}],
        ids=["expired", "deactivated", "minimum raised"],
    )
    def test_an_attacker_keeping_a_voucher_that_became_invalid_after_entering_it_pays_the_full_price(
        self, customer_client, change
    ):
        """A voucher used up after it was entered is refused with a message instead, see
        ``test_voucher_reservation.TestOrderingWithAVoucherUsedUpAfterItWasShown``."""
        voucher()
        assert set_voucher(customer_client, "TEN")["is_valid_voucher"] is True
        Voucher.objects.filter(number="TEN").update(**change)

        place_order(customer_client)

        order = Order.objects.get()
        assert (order.price, order.voucher_price) == pytest.approx((FULL_PRICE, 0))

    def test_an_attacker_lowering_the_cart_below_the_minimum_after_entering_the_voucher_pays_the_full_price(
        self, customer_client, customer
    ):
        voucher(effective_from=150)
        item = Cart.objects.get(user=customer.user).get_items()[0]
        customer_client.post(
            reverse("lfs_refresh_cart"),
            {
                f"amount-cart-item_{item.pk}": 2,
                "shipping_method": customer.selected_shipping_method.pk,
                "payment_method": customer.selected_payment_method.pk,
            },
        )  # 200 in the cart
        assert set_voucher(customer_client, "TEN")["is_valid_voucher"] is True

        item = Cart.objects.get(user=customer.user).get_items()[0]
        customer_client.post(
            reverse("lfs_refresh_cart"),
            {
                f"amount-cart-item_{item.pk}": 1,
                "shipping_method": customer.selected_shipping_method.pk,
                "payment_method": customer.selected_payment_method.pk,
            },
        )
        place_order(customer_client)

        order = Order.objects.get()
        assert (order.price, order.voucher_price) == pytest.approx((FULL_PRICE, 0))
        assert used_amount() == 0

    def test_an_attacker_guessing_an_unknown_number_gets_nothing(self, customer_client):
        voucher()

        answer = set_voucher(customer_client, "TEM")
        place_order(customer_client)

        assert answer["is_valid_voucher"] is False
        assert Order.objects.get().price == pytest.approx(FULL_PRICE)
        assert used_amount() == 0

    def test_an_attacker_cannot_put_an_invalid_voucher_in_the_session_through_the_cart(self, customer_client):
        voucher(active=False)
        set_voucher(customer_client, "TEN")

        customer_client.post(reverse("lfs_check_voucher_cart"), {"voucher": "TEN"})
        customer_client.post(reverse("lfs_check_voucher"), {"voucher": "TEN"})
        place_order(customer_client, voucher="TEN", voucher_number="TEN")

        assert Order.objects.get().price == pytest.approx(FULL_PRICE)


class TestVouchersWithoutLimit:
    @pytest.mark.parametrize("limit", [None, 0], ids=["empty limit", "limit 0"])
    def test_a_voucher_without_limit_is_redeemed_with_the_order(self, customer_client, limit):
        voucher(limit=limit)

        set_voucher(customer_client, "TEN")
        place_order(customer_client)

        order = Order.objects.get()
        assert (order.price, order.voucher_price, order.voucher_number) == (pytest.approx(FULL_PRICE - 10), 10, "TEN")
        assert used_amount() == 1


class TestUsingAVoucherMoreOftenThanAllowed:
    def test_an_attacker_applying_a_voucher_twice_gets_it_once(self, customer_client):
        voucher(limit=5)

        set_voucher(customer_client, "TEN")
        set_voucher(customer_client, "TEN")
        customer_client.post(reverse("lfs_check_voucher"))
        place_order(customer_client, voucher="TEN")

        order = Order.objects.get()
        assert (order.price, order.voucher_price) == pytest.approx((FULL_PRICE - 10, 10))
        assert used_amount() == 1

    def test_an_attacker_cannot_use_a_single_use_voucher_someone_else_entered_first(
        self, customer_client, customer, product, standard_shipping
    ):
        """The first customer entering the voucher holds its use; the second is refused and pays the full price, even
        when ordering first."""
        voucher(limit=1)
        other = Client()
        other.post(reverse("lfs_add_to_cart"), {"action": "add-to-cart", "product_id": product.pk})
        other_customer = Customer.objects.get(session=other.session.session_key)
        other_customer.selected_invoice_address.__class__.objects.filter(
            pk__in=[other_customer.selected_invoice_address.pk, other_customer.selected_shipping_address.pk]
        ).update(
            firstname="Eve",
            lastname="Doe",
            line1="Street 1",
            city="Berlin",
            zip_code="10115",
            email="e@x.org",
            phone="1",
        )
        assert set_voucher(other, "TEN")["is_valid_voucher"] is True
        assert set_voucher(customer_client, "TEN")["is_valid_voucher"] is False

        place_order(customer_client)
        place_order(other)

        first, second = Order.objects.order_by("pk")
        assert (first.voucher_price, second.voucher_price) == pytest.approx((0, 10))
        assert first.price == pytest.approx(FULL_PRICE)
        assert used_amount() == 1

    @pytest.mark.parametrize(
        "module",
        ["", "lfs.checkout.tests.test_payment_processing.OrderFirstProcessor"],
        ids=["no module", "order first"],
    )
    def test_a_voucher_used_up_by_another_order_between_check_and_redemption_places_no_order(
        self, customer_client, customer, module
    ):
        """Two orders at the same time: the other order takes the last use after this order checked the voucher and
        before it reserves it, simulated in the database right before this order loads the voucher by its id to lock
        it and count its uses. Without a payment module and with one paid after the order is created."""
        if module:
            customer.selected_payment_method = PaymentMethod.objects.create(name="Provider", active=True, module=module)
            customer.save()
        voucher(limit=1)
        assert set_voucher(customer_client, "TEN")["is_valid_voucher"] is True
        table = Voucher._meta.db_table
        locking_select = f'FROM "{table}" WHERE "{table}"."id" ='

        def other_order_redeems_first(execute, sql, params, many, context):
            if sql.startswith("SELECT") and locking_select in sql and not other_order_redeems_first.done:
                other_order_redeems_first.done = True
                context["cursor"].execute(f'UPDATE "{table}" SET "used_amount" = 1')  # noqa: S608
            return execute(sql, params, many, context)

        other_order_redeems_first.done = False
        with connection.execute_wrapper(other_order_redeems_first):
            response = place_order(customer_client)

        assert other_order_redeems_first.done
        assert response.status_code == 302
        assert response.url == reverse("lfs_checkout_check_and_pay")
        assert [str(m) for m in get_messages(response.wsgi_request)] == [
            "The voucher has been used up meanwhile, please check your order."
        ]
        assert Order.objects.count() == 0
        assert Cart.objects.get(user=customer.user).get_items()  # the cart is kept for the next try

        place_order(customer_client)

        order = Order.objects.get()
        assert (order.price, order.voucher_price) == pytest.approx((FULL_PRICE, 0))
        assert used_amount() == 1

    def test_an_attacker_cannot_reuse_a_voucher_after_ordering_with_it(self, customer_client, customer, product):
        voucher(limit=1)
        set_voucher(customer_client, "TEN")
        place_order(customer_client)

        customer_client.post(reverse("lfs_add_to_cart"), {"action": "add-to-cart", "product_id": product.pk})
        answer = set_voucher(customer_client, "TEN")
        place_order(customer_client)

        second = Order.objects.order_by("pk").last()
        assert answer["is_valid_voucher"] is False
        assert (second.price, second.voucher_price) == pytest.approx((FULL_PRICE, 0))
        assert used_amount() == 1

    def test_a_deleted_voucher_no_longer_lowers_the_order(self, customer_client):
        voucher()
        set_voucher(customer_client, "TEN")

        customer_client.post(reverse("lfs_delete_voucher"))
        place_order(customer_client)

        assert Order.objects.get().price == pytest.approx(FULL_PRICE)
        assert used_amount() == 0


class TestVoucherValues:
    def test_a_voucher_worth_more_than_the_cart_makes_the_order_free_not_negative(self, customer_client):
        voucher(value=500)
        set_voucher(customer_client, "TEN")

        place_order(customer_client)

        order = Order.objects.get()
        assert order.price == 0
        assert order.tax >= 0

    def test_a_percentage_voucher_counts_only_on_the_products(self, customer_client):
        voucher(kind_of=PERCENTAGE, value=10)
        set_voucher(customer_client, "TEN")

        place_order(customer_client, voucher_price="100")

        order = Order.objects.get()
        assert (order.price, order.voucher_price) == pytest.approx((FULL_PRICE - 10, 10))
