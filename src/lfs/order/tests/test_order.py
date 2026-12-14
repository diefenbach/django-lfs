"""Turning a cart into an order with ``add_order``: what the order keeps (addresses, prices, methods, delivery time,
bank account, items with their properties, discounts and voucher), what it changes (stock, cart, session, order
number), and the order's own helpers (pay link, items of deleted products, tracking snapshot)."""

from decimal import Decimal

import datetime

import pytest
from django.contrib.auth.models import AnonymousUser, User
from django.contrib.sessions.backends.db import SessionStore
from django.core.cache import cache
from django.db.models import QuerySet
from django.test import RequestFactory

from lfs.addresses.models import Address
from lfs.cart.models import Cart, CartItem, CartItemPropertyValue
from lfs.catalog.models import (
    Category,
    DeliveryTime,
    GroupsPropertiesRelation,
    Product,
    Property,
    PropertyGroup,
    PropertyOption,
)
from lfs.catalog.settings import CONFIGURABLE_PRODUCT, DELIVERY_TIME_UNIT_DAYS, PROPERTY_SELECT_FIELD
from lfs.core.models import Country
from lfs.customer.models import BankAccount, Customer
from lfs.discounts.models import Discount
from lfs.discounts.settings import DISCOUNT_TYPE_ABSOLUTE
from lfs.order.models import Order, OrderItem
from lfs.order.settings import SUBMITTED
from lfs.order.utils import add_order, order_to_tracking_snapshot
from lfs.order_numbers.models import OrderNumberGenerator
from lfs.payment.models import PaymentMethod
from lfs.shipping.models import ShippingMethod
from lfs.tax.models import Tax
from lfs.voucher.models import Voucher
from lfs.voucher.settings import ABSOLUTE

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("shop")]

TODAY = datetime.date.today()


@pytest.fixture
def tax():
    return Tax.objects.create(rate=19)


@pytest.fixture
def session_key():
    """The key of the visitor's session, which the customer and the cart belong to."""
    session = SessionStore()
    session.create()
    return session.session_key


@pytest.fixture
def new_request(session_key):
    """Return a new request of the visitor, with POST data and an optional logged-in user."""

    def make(data=None, user=None):
        request = RequestFactory().post("/", data or {})
        request.user = user or AnonymousUser()
        request.session = SessionStore(session_key=session_key)
        return request

    return make


@pytest.fixture
def standard(tax):
    """Standard shipping: 1 (gross), delivered within 3 to 10 days."""
    delivery_time = DeliveryTime.objects.create(min=3, max=10, unit=DELIVERY_TIME_UNIT_DAYS)
    return ShippingMethod.objects.create(name="Standard", active=True, price=1, tax=tax, delivery_time=delivery_time)


@pytest.fixture
def customer(standard, tax, session_key):
    """A visitor with an Irish shipping and a US invoice address, standard shipping and direct debit."""
    direct_debit = PaymentMethod.objects.create(name="Direct Debit", active=True, tax=tax)

    def address(**fields):
        return Address.objects.create(company_name="Doe Ltd.", lastname="Doe", **fields)

    return Customer.objects.create(
        session=session_key,
        selected_shipping_method=standard,
        selected_payment_method=direct_debit,
        selected_shipping_address=address(
            firstname="John", line1="Street 42", city="Gotham", zip_code="2342", country=Country.objects.get(code="ie")
        ),
        selected_invoice_address=address(
            firstname="Jane",
            line1="Street 43",
            city="Smallville",
            zip_code="2443",
            country=Country.objects.get(code="us"),
            email="jane@example.com",
        ),
    )


@pytest.fixture
def cart(customer, tax, session_key):
    """The visitor's cart: two of product 1 (1.10 each) and three of product 2 (2.20 each)."""
    cart = Cart.objects.create(session=session_key)
    for n, (price, amount) in enumerate([(1.1, 2), (2.2, 3)], start=1):
        product = Product.objects.create(
            name=f"Product {n}", slug=f"product-{n}", sku=f"sku-{n}", price=price, tax=tax, active=True
        )
        CartItem.objects.create(cart=cart, product=product, amount=amount)
    return cart


class TestTheOrder:
    def test_keeps_prices_and_methods_of_the_cart(self, new_request, cart):
        order = add_order(new_request())

        assert order.state == SUBMITTED
        assert (order.price, order.tax) == (Decimal("9.80"), Decimal("1.56"))  # 8.80 for the products, 1 shipping
        assert (order.shipping_method.name, order.shipping_price, order.shipping_tax) == (
            "Standard",
            1,
            Decimal("0.16"),
        )
        assert (order.payment_method.name, order.payment_price, order.payment_tax) == ("Direct Debit", 0, 0)
        assert order.delivery_time.as_string() == "3-10 days"

    def test_keeps_each_item_with_the_prices_at_the_time_of_the_order(self, new_request, cart):
        order = add_order(new_request())

        assert [
            (i.product_name, i.product_sku, i.product_amount, i.product_price_gross, i.product_tax)
            for i in order.items.all()
        ] == [
            ("Product 1", "sku-1", Decimal("2"), Decimal("1.10"), Decimal("0.18")),
            ("Product 2", "sku-2", Decimal("3"), Decimal("2.20"), Decimal("0.35")),
        ]
        assert [i.price_gross for i in order.items.all()] == [Decimal("2.20"), Decimal("6.60")]

    def test_copies_the_addresses_so_later_changes_do_not_touch_the_order(self, new_request, cart, customer):
        order = add_order(new_request())
        customer.selected_invoice_address.city = "Metropolis"
        customer.selected_invoice_address.save()

        order = Order.objects.get(pk=order.pk)
        assert (order.invoice_address.firstname, order.invoice_address.city) == ("Jane", "Smallville")
        assert (order.shipping_address.firstname, order.shipping_address.country.code) == ("John", "ie")
        assert order.invoice_address.order == order
        assert (order.customer_firstname, order.customer_lastname) == ("Jane", "Doe")

    def test_a_visitor_is_reached_at_the_invoice_email_and_a_customer_at_the_account_email(
        self, new_request, session_key, cart, customer
    ):
        assert add_order(new_request()).customer_email == "jane@example.com"

        user = User.objects.create_user(username="joe", email="joe@example.com")
        Customer.objects.filter(pk=customer.pk).update(user=user)
        cart = Cart.objects.create(session=session_key, user=user)
        CartItem.objects.create(cart=cart, product=Product.objects.first(), amount=1)
        cache.clear()

        order = add_order(new_request(user=user))

        assert (order.user, order.customer_email) == (user, "joe@example.com")

    def test_keeps_the_message_the_delivery_date_and_the_bank_account(self, new_request, cart, customer):
        customer.selected_bank_account = BankAccount.objects.create(
            account_number="DE02 1203", bank_identification_code="BYLADEM1001", bank_name="Bank", depositor="Jane"
        )
        customer.save()

        order = add_order(new_request({"message": "Ring twice", "requested_delivery_date": "2026-12-24 10:00"}))

        order = Order.objects.get(pk=order.pk)
        assert order.message == "Ring twice"
        assert order.requested_delivery_date.date() == datetime.date(2026, 12, 24)
        assert (order.account_number, order.bank_name, order.depositor) == ("DE02 1203", "Bank", "Jane")

    def test_keeps_the_chosen_options_of_a_configurable_product(self, new_request, cart, tax):
        group = PropertyGroup.objects.create(name="T-Shirts")
        colour = Property.objects.create(name="colour", title="Colour", type=PROPERTY_SELECT_FIELD)
        GroupsPropertiesRelation.objects.create(group=group, property=colour)
        red = PropertyOption.objects.create(property=colour, name="Red", price=2)
        shirt = Product.objects.create(
            name="Shirt", slug="shirt", price=5, tax=tax, active=True, sub_type=CONFIGURABLE_PRODUCT
        )
        item = CartItem.objects.create(cart=cart, product=shirt, amount=1)
        CartItemPropertyValue.objects.create(cart_item=item, property=colour, property_group=group, value=str(red.pk))

        order = add_order(new_request())

        shirt_item = order.items.get(product=shirt)
        assert [(p["title"], p["value"], p["price"]) for p in shirt_item.get_properties()] == [("Colour", "Red", 2.0)]


class TestWhatAnOrderChanges:
    def test_lowers_the_stock_of_products_whose_stock_is_managed(self, new_request, cart):
        managed, unmanaged = Product.objects.order_by("pk")
        Product.objects.filter(pk=managed.pk).update(manage_stock_amount=True, stock_amount=10)
        Product.objects.filter(pk=unmanaged.pk).update(stock_amount=10)

        add_order(new_request())

        assert [p.stock_amount for p in Product.objects.order_by("pk")] == [8, 10]

    def test_empties_the_cart_and_forgets_the_voucher_but_keeps_the_order_for_the_thank_you_page(
        self, new_request, cart
    ):
        request = new_request()
        request.session["voucher"] = "NONE"

        order = add_order(request)

        assert not Cart.objects.exists()
        assert "voucher" not in request.session
        assert request.session["order"] == order.pk

    def test_orders_get_consecutive_numbers(self, new_request, session_key, cart, customer):
        first = add_order(new_request())
        CartItem.objects.create(
            cart=Cart.objects.create(session=session_key), product=Product.objects.first(), amount=1
        )

        second = add_order(new_request())

        assert int(second.number) == int(first.number) + 1

    def test_the_first_order_survives_a_checkout_that_creates_the_number_generator_at_the_same_time(
        self, new_request, cart, mocker
    ):
        """Before a shop's first order there is no generator row; two checkouts at once both try to create it.

        The other checkout's insert is placed between this checkout's lookup and its own insert, where it lands
        when two customers order at the same moment.
        """
        OrderNumberGenerator.objects.all().delete()
        get = QuerySet.get

        def other_checkout_creates_the_row_meanwhile(queryset, *args, **kwargs):
            if queryset.model is OrderNumberGenerator and not OrderNumberGenerator.objects.exists():
                OrderNumberGenerator.objects.bulk_create([OrderNumberGenerator(id="order_number")])
                raise OrderNumberGenerator.DoesNotExist
            return get(queryset, *args, **kwargs)

        mocker.patch.object(QuerySet, "get", autospec=True, side_effect=other_checkout_creates_the_row_meanwhile)

        order = add_order(new_request())

        assert int(order.number) == 1
        assert OrderNumberGenerator.objects.get(id="order_number").last == 1

    def test_without_a_cart_there_is_no_order(self, new_request, customer):
        assert add_order(new_request()) is None
        assert not Order.objects.exists()


class TestDiscountsAndVouchers:
    @pytest.fixture
    def discounts(self, tax):
        """A discount of 10 that sums up with others and a special offer of 11 that does not."""
        Discount.objects.create(
            name="Summer", active=True, value=10, type=DISCOUNT_TYPE_ABSOLUTE, tax=tax, sums_up=True
        )
        Discount.objects.create(
            name="Special offer", active=True, value=11, type=DISCOUNT_TYPE_ABSOLUTE, tax=tax, sums_up=False
        )

    def voucher(self, tax, value: float) -> Voucher:
        return Voucher.objects.create(
            number="AAAA", kind_of=ABSOLUTE, value=value, sums_up=True, start_date=TODAY, end_date=TODAY, tax=tax
        )

    def discount_items(self, order: Order) -> list[tuple[str, float]]:
        return [(i.product_name, i.price_gross) for i in order.items.filter(product=None)]

    def test_the_best_discount_is_kept_as_a_negative_item(self, new_request, cart, discounts):
        order = add_order(new_request())

        assert self.discount_items(order) == [("Special offer", Decimal("-11.00"))]
        assert OrderItem.objects.get(product_name="Special offer").price_net == Decimal("-9.24")  # -11 / 1.19
        assert order.price == 0  # 9.80 minus 11, but never below zero

    def test_summing_discount_and_voucher_win_when_they_are_worth_more(self, new_request, cart, discounts, tax):
        voucher = self.voucher(tax, 12)
        request = new_request()
        request.session["voucher"] = "AAAA"

        order = add_order(request)

        assert self.discount_items(order) == [("Summer", Decimal("-10.00"))]
        assert (order.voucher_number, order.voucher_price) == ("AAAA", 12.0)
        voucher.refresh_from_db()
        assert voucher.used_amount == 1

    def test_a_voucher_that_is_worth_less_than_the_best_discount_is_not_used(self, new_request, cart, tax):
        Discount.objects.create(
            name="Summer", active=True, value=10, type=DISCOUNT_TYPE_ABSOLUTE, tax=tax, sums_up=True
        )
        Discount.objects.create(
            name="Special offer", active=True, value=25, type=DISCOUNT_TYPE_ABSOLUTE, tax=tax, sums_up=False
        )
        voucher = self.voucher(tax, 12)
        request = new_request()
        request.session["voucher"] = "AAAA"

        order = add_order(request)

        assert self.discount_items(order) == [("Special offer", Decimal("-25.00"))]
        assert (order.voucher_number, order.voucher_price) == ("", 0)
        voucher.refresh_from_db()
        assert voucher.used_amount == 0


class TestOrderHelpers:
    def test_an_order_without_an_online_payment_has_no_pay_link(self, new_request, cart):
        assert add_order(new_request()).get_pay_link() == ""

    def test_items_keep_their_name_when_the_product_is_deleted(self, new_request, cart):
        order = add_order(new_request())

        Product.objects.get(name="Product 1").delete()

        item = order.items.get(product_name="Product 1")
        assert (item.product, item.amount) == (None, 2)

    def test_the_tracking_snapshot_lists_number_value_and_items(self, new_request, cart):
        order = add_order(new_request())

        snapshot = order_to_tracking_snapshot(order)

        assert snapshot["order_id"] == str(order.number)
        assert (snapshot["value"], snapshot["tax"], snapshot["shipping"]) == (9.8, 1.56, 1.0)
        assert [(i["sku"], i["price"], i["quantity"]) for i in snapshot["line_items"]] == [
            ("sku-1", 1.1, 2),
            ("sku-2", 2.2, 3),
        ]
        assert order_to_tracking_snapshot(None) is None

    def test_the_tracking_snapshot_has_the_category_unless_the_product_is_gone(self, new_request, cart):
        Category.objects.create(name="Garden", slug="garden").products.set(Product.objects.all())
        order = add_order(new_request())
        Product.objects.get(name="Product 2").delete()

        snapshot = order_to_tracking_snapshot(order)

        assert sorted((i["sku"], i["category"]) for i in snapshot["line_items"]) == [
            ("sku-1", "Garden"),
            ("sku-2", None),
        ]
