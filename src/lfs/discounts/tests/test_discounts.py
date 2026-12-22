"""Discounts against real carts: which discounts apply (active, criteria, products in the cart), how much they are
worth (absolute, a percentage of the cart or of the discounted products' lines), how their tax is split off, how
discounts that sum up and those that do not are combined, and how they reach the order."""

from decimal import Decimal
import datetime

import pytest
from django.core.cache import cache

from lfs.cart import utils as cart_utils
from lfs.cart.models import CartItem
from lfs.catalog.models import Product
from lfs.criteria.models import CartPriceCriterion
from lfs.customer import utils as customer_utils
from lfs.discounts.models import Discount
from lfs.discounts.settings import DISCOUNT_TYPE_ABSOLUTE, DISCOUNT_TYPE_PERCENTAGE
from lfs.discounts.utils import get_discounts_data, get_valid_discounts
from lfs.order.utils import add_order
from lfs.tax.models import Tax
from lfs.voucher.models import Voucher
from lfs.voucher.settings import ABSOLUTE as VOUCHER_ABSOLUTE

pytestmark = pytest.mark.usefixtures("shop")

ABSOLUTE, PERCENTAGE = DISCOUNT_TYPE_ABSOLUTE, DISCOUNT_TYPE_PERCENTAGE
TODAY = datetime.date.today()


def add_to_cart(request, price: float, amount: int = 1) -> Product:
    """Put ``amount`` pieces of a new product costing ``price`` (gross) into the visitor's cart."""
    cart = cart_utils.get_cart(request) or cart_utils.create_cart(request)
    n = Product.objects.count()
    product = Product.objects.create(name=f"Product {n}", slug=f"product-{n}", price=price, active=True)
    CartItem.objects.create(cart=cart, product=product, amount=amount)
    return product


def discount(name: str = "Summer", value: float = 10.0, discount_type: int = ABSOLUTE, **fields) -> Discount:
    """Create an active discount."""
    return Discount.objects.create(name=name, value=value, type=discount_type, active=True, **fields)


def valid(request) -> dict[str, dict]:
    """Return the valid discounts by name."""
    return {d["name"]: d for d in get_valid_discounts(request)}


class TestWhichDiscountsApply:
    def test_only_active_discounts(self, request_):
        add_to_cart(request_, 100.0)
        discount("Summer")
        Discount.objects.create(name="Winter", value=5.0, active=False)

        assert list(valid(request_)) == ["Summer"]

    def test_a_criterion_decides(self, request_):
        big_carts = discount("Big carts")
        CartPriceCriterion.objects.create(content=big_carts, operator=CartPriceCriterion.GREATER_THAN, value=100)

        add_to_cart(request_, 50.0)
        assert valid(request_) == {}

        cache.clear()
        add_to_cart(request_, 80.0)
        assert list(valid(request_)) == ["Big carts"]

    def test_a_product_discount_needs_one_of_its_products_in_the_cart(self, request_):
        lamp = Product.objects.create(name="Lamp", slug="lamp", price=40.0, active=True)
        lamps = discount("Lamps")
        lamps.products.add(lamp)

        add_to_cart(request_, 100.0)
        assert valid(request_) == {}

        CartItem.objects.create(cart=cart_utils.get_cart(request_), product=lamp, amount=1)
        cache.clear()
        assert list(valid(request_)) == ["Lamps"]

    def test_a_product_discount_does_not_break_a_visitor_without_cart(self, request_):
        lamps = discount("Lamps")
        lamps.products.add(Product.objects.create(name="Lamp", slug="lamp", price=40.0, active=True))

        assert valid(request_) == {}


class TestValue:
    def test_an_absolute_discount_is_its_value(self, request_):
        add_to_cart(request_, 100.0)
        discount(value=15.0)

        assert valid(request_)["Summer"]["price_gross"] == 15.0

    def test_a_percentage_discount_is_a_share_of_the_cart(self, request_):
        add_to_cart(request_, 150.0)
        add_to_cart(request_, 25.0, amount=2)
        discount(value=10.0, discount_type=PERCENTAGE)

        assert valid(request_)["Summer"]["price_gross"] == Decimal("20.00")

    def test_a_percentage_product_discount_is_a_share_of_its_products_lines_only(self, request_):
        add_to_cart(request_, 100.0)
        lamp = add_to_cart(request_, 40.0, amount=2)
        lamps = discount("Lamps", value=10.0, discount_type=PERCENTAGE)
        lamps.products.add(lamp)

        assert valid(request_)["Lamps"]["price_gross"] == Decimal("8.00")

    @pytest.mark.parametrize("amount, expected", [(1, 10.0), (3, 30.0)])
    def test_an_absolute_product_discount_is_taken_off_each_piece(self, request_, amount, expected):
        add_to_cart(request_, 100.0)
        lamp = add_to_cart(request_, 40.0, amount=amount)
        lamps = discount("Lamps", value=10.0)
        lamps.products.add(lamp)

        assert valid(request_)["Lamps"]["price_gross"] == pytest.approx(expected)

    def test_an_absolute_product_discount_takes_at_most_the_line_price(self, request_):
        add_to_cart(request_, 100.0)
        lamp = add_to_cart(request_, 4.0, amount=3)
        lamps = discount("Lamps", value=10.0)
        lamps.products.add(lamp)

        assert valid(request_)["Lamps"]["price_gross"] == Decimal("12.00")

    def test_the_tax_is_split_off_the_gross_value(self, request_):
        add_to_cart(request_, 100.0)
        discount(value=11.9, tax=Tax.objects.create(rate=19))

        summer = valid(request_)["Summer"]
        assert (summer["price_gross"], summer["tax"], summer["price_net"]) == (
            Decimal("11.90"),
            Decimal("1.90"),
            Decimal("10.00"),
        )

    def test_an_absolute_discount_without_tax_has_none(self, request_):
        add_to_cart(request_, 100.0)
        discount(value=10.0)

        assert valid(request_)["Summer"]["tax"] == 0.0


class TestCombiningDiscounts:
    def test_discounts_that_sum_up_are_added(self, request_):
        add_to_cart(request_, 100.0)
        discount("Summer", value=10.0, sums_up=True)
        discount("Loyalty", value=5.0, sums_up=True)

        data = get_discounts_data(request_)

        assert data["summed_up_value"] == 15.0
        assert sorted(d["name"] for d in data["summed_up_discounts"]) == ["Loyalty", "Summer"]

    def test_of_the_discounts_that_do_not_sum_up_the_largest_counts(self, request_):
        add_to_cart(request_, 100.0)
        discount("Small", value=5.0, sums_up=False)
        discount("Large", value=12.0, sums_up=False)

        data = get_discounts_data(request_)

        assert (data["max_value"], [d["name"] for d in data["max_discounts"]]) == (12.0, ["Large"])
        assert data["summed_up_value"] == 0.0


class TestCombiningDiscountsAndAVoucher:
    """The customer gets the sum of the discounts (and the voucher) that sum up, or the single largest discount or
    voucher that does not, whichever is more."""

    @pytest.mark.parametrize(
        "discounts, voucher, total, used_discounts, uses_voucher",
        [
            ([(5, True), (3, True)], (3, False), 92.0, ["A", "B"], False),
            ([(5, True), (3, True)], (10, False), 90.0, [], True),
            ([(5, True), (3, True)], (3, True), 89.0, ["A", "B"], True),
            ([(5, True), (3, True), (6, False)], None, 92.0, ["A", "B"], False),
            ([(5, True), (3, True), (9, False)], None, 91.0, ["C"], False),
            ([(5, False)], (3, True), 95.0, ["A"], False),
        ],
    )
    def test_the_cart_total_takes_whichever_gives_more(
        self, request_, discounts, voucher, total, used_discounts, uses_voucher
    ):
        cart = cart_utils.create_cart(request_)
        CartItem.objects.create(
            cart=cart, product=Product.objects.create(name="Lamp", slug="lamp", price=100.0, active=True), amount=1
        )
        for name, (value, sums_up) in zip("ABC", discounts):
            discount(name, value=float(value), sums_up=sums_up)
        if voucher:
            value, sums_up = voucher
            Voucher.objects.create(
                number="V", kind_of=VOUCHER_ABSOLUTE, value=value, sums_up=sums_up, start_date=TODAY, end_date=TODAY
            )
            request_.session["voucher"] = "V"

        price, *_, use_voucher, applied = cart.get_order_data(request_)

        assert (price, sorted(d["name"] for d in applied), use_voucher) == (total, used_discounts, uses_voucher)


class TestDiscountsInTheOrder:
    def test_a_percentage_discount_without_own_tax_takes_its_share_of_the_carts_tax(self, request_):
        cart = cart_utils.create_cart(request_)
        taxed = Product.objects.create(
            name="Taxed", slug="taxed", price=119.0, tax=Tax.objects.create(rate=19), active=True
        )
        CartItem.objects.create(cart=cart, product=taxed, amount=1)
        discount(value=10.0, discount_type=PERCENTAGE)

        summer = valid(request_)["Summer"]

        assert (summer["price_gross"], summer["tax"], summer["price_net"]) == (
            Decimal("11.90"),
            Decimal("1.90"),
            Decimal("10.00"),
        )

    def test_the_order_lists_each_discount_as_a_negative_item(self, request_):
        add_to_cart(request_, 100.0)
        discount(value=11.9, tax=Tax.objects.create(rate=19))
        customer = customer_utils.get_or_create_customer(request_)
        customer.selected_invoice_address.email = "jane@example.com"
        customer.selected_invoice_address.save()

        order = add_order(request_)

        item = order.items.get(product_name="Summer")
        assert (item.price_gross, item.price_net, item.tax) == (Decimal("-11.90"), Decimal("-10.00"), Decimal("-1.90"))
        assert order.price == Decimal("88.10")

    def test_an_absolute_product_discount_lowers_the_order_by_its_value_per_piece(self, request_):
        lamp = add_to_cart(request_, 40.0, amount=3)
        lamps = discount("Lamps", value=10.0, tax=Tax.objects.create(rate=25))
        lamps.products.add(lamp)
        customer = customer_utils.get_or_create_customer(request_)
        customer.selected_invoice_address.email = "jane@example.com"
        customer.selected_invoice_address.save()

        order = add_order(request_)

        item = order.items.get(product_name="Lamps")
        assert (item.price_gross, item.price_net, item.tax) == (Decimal("-30.00"), Decimal("-24.00"), Decimal("-6.00"))
        assert order.price == Decimal("90.00")
