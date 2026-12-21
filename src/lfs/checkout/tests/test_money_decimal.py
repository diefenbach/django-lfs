"""Money in the cart and the checkout is Decimal since LFS 2.0: the amounts the pages, the order data and the
analytics snapshots get, the comparisons of price criteria, the price formula of configurable products, and price
calculators written for LFS 1.x that still return floats."""

import datetime
from decimal import Decimal

import pytest
from django.contrib.sessions.backends.db import SessionStore
from django.test import RequestFactory
from django.urls import reverse

from lfs.cart.models import Cart, CartItem
from lfs.cart.utils import cart_items_to_tracking_snapshot
from lfs.catalog.models import Product
from lfs.catalog.settings import CONFIGURABLE_PRODUCT
from lfs.criteria.models import CartPriceCriterion
from lfs.criteria.settings import EQUAL
from lfs.gross_price.calculator import GrossPriceCalculator
from lfs.order.models import Order
from lfs.plugins import PriceCalculator
from lfs.shipping.calculator import GrossShippingMethodPriceCalculator
from lfs.shipping.models import ShippingMethod
from lfs.voucher.models import Voucher
from lfs.voucher.settings import PERCENTAGE

pytestmark = pytest.mark.django_db

TODAY = datetime.date.today()


class FloatPriceCalculator(GrossPriceCalculator):
    """A product price calculator written for LFS 1.x: it returns floats with a half cent."""

    def get_price(self, with_properties: bool = True, amount: float = 1) -> float:  # type: ignore[override]
        return 15.325


class FloatShippingCalculator(GrossShippingMethodPriceCalculator):
    """A shipping price calculator written for LFS 1.x, like the Höhne shops' ones: fixed float prices."""

    def get_price_gross(self) -> float:  # type: ignore[override]
        return 170.0

    def get_price_net(self) -> float:  # type: ignore[override]
        return 142.857


@pytest.fixture
def spade(product):
    """The customer's product, at a price with a half cent: 15.325, a float 15.32499..., from a calculator (a stored
    price holds whole cents)."""
    product.price_calculator = "lfs.checkout.tests.test_money_decimal.FloatPriceCalculator"
    product.save()
    return product


@pytest.mark.filterwarnings("ignore::DeprecationWarning")
def test_the_cart_shows_decimal_amounts_rounded_to_cents(customer_client, spade):
    Voucher.objects.create(number="V1", kind_of=PERCENTAGE, value=10, start_date=TODAY, end_date=TODAY, active=True)
    customer_client.post(reverse("lfs_set_voucher"), {"voucher": "V1"})

    context = customer_client.get(reverse("lfs_cart")).context

    amounts = {
        "line": context["cart_items"][0]["product_price_gross"],
        "voucher": context["voucher_value"],
        "total": context["cart_price"],
        "tax": context["cart_tax"],
    }
    # 15.33 - 1.53; tax 2.45 - 0.25
    expected = {"line": "15.33", "voucher": "1.53", "total": "13.80", "tax": "2.20"}
    assert amounts == {key: Decimal(value) for key, value in expected.items()}
    assert all(type(value) is Decimal for value in amounts.values())


@pytest.mark.filterwarnings("ignore::DeprecationWarning")
def test_the_order_data_are_decimals(customer, spade):
    request = RequestFactory().get("/")
    request.user = customer.user
    request.session = SessionStore()

    price, tax, _, shipping_costs, _, payment_costs, voucher_data, discounts_data, *_ = Cart.objects.get(
        user=customer.user
    ).get_order_data(request)

    assert (price, tax) == (Decimal("16.33"), Decimal("2.61"))  # with 1.00 shipping (0.16 tax)
    assert shipping_costs == {"price_net": Decimal("0.84"), "price_gross": Decimal("1.00"), "tax": Decimal("0.16")}
    assert all(type(value) is Decimal for value in [price, tax, *shipping_costs.values(), *payment_costs.values()])
    assert type(voucher_data["voucher_value"]) is Decimal
    assert type(discounts_data["summed_up_value"]) is Decimal


def test_an_order_is_placed_with_a_price_calculator_that_returns_floats(customer_client, product):
    product.price_calculator = "lfs.checkout.tests.test_money_decimal.FloatPriceCalculator"
    product.save()

    with pytest.warns(DeprecationWarning, match="FloatPriceCalculator.get_price returned float"):
        customer_client.post(reverse("lfs_checkout_check_and_pay"))

    order = Order.objects.get()
    assert (order.items.get().price_gross, order.price) == (Decimal("15.33"), Decimal("16.33"))


def test_an_order_is_placed_with_a_shipping_calculator_that_returns_floats(customer_client, standard_shipping):
    standard_shipping.price_calculator = "lfs.checkout.tests.test_money_decimal.FloatShippingCalculator"
    standard_shipping.save()

    with pytest.warns(DeprecationWarning, match="FloatShippingCalculator.get_price_gross returned float"):
        customer_client.post(reverse("lfs_checkout_check_and_pay"))

    order = Order.objects.get()
    assert (order.shipping_price, order.shipping_tax, order.price) == (
        Decimal("170.00"),
        Decimal("27.14"),
        Decimal("270.00"),
    )


def test_a_cart_price_criterion_compares_the_rounded_total_to_the_cent(customer, product, tax):
    """Lines of 0.10 and 0.20 make 0.30; the criterion's value is the float 0.3."""
    product.price = 0.1
    product.save()
    other = Product.objects.create(name="Rake", slug="rake", sku="sku-rake", price=0.2, tax=tax, active=True)
    CartItem.objects.create(cart=Cart.objects.get(user=customer.user), product=other, amount=1)
    express = ShippingMethod.objects.create(name="Express", active=True, price=0, priority=-1, tax=tax)
    CartPriceCriterion.objects.create(content=express, operator=EQUAL, value=0.3)
    request = RequestFactory().get("/")
    request.user = customer.user
    request.session = SessionStore()

    assert express.is_valid(request)


def test_the_price_formula_of_a_configurable_product_counts_its_numbers_as_written(customer, product):
    """10 % of 1.15 is 0.115 exactly, not the float 0.11499999999999999."""
    product.sub_type = CONFIGURABLE_PRODUCT
    product.active_price_calculation = True
    product.price_calculation = "1.15 * 0.1"
    product.save()
    item = CartItem.objects.get(product=product)

    assert item.get_calculated_price(RequestFactory().get("/")) == Decimal("0.115")


def test_the_tracking_snapshot_of_the_cart_has_numbers_that_add_up(customer, product):
    """Three units of 0.10 are 0.30; the unit price times the float amount is 0.30000000000000004."""
    product.price = 0.1
    product.save()
    item = CartItem.objects.get(product=product)
    item.amount = 3
    item.save()
    request = RequestFactory().get("/")
    request.user = customer.user

    snapshot = cart_items_to_tracking_snapshot(request, [item])

    assert snapshot["value"] == 0.3
    assert snapshot["line_items"][0]["price"] == 0.1
    assert type(snapshot["value"]) is float


def test_the_cart_page_asks_the_price_calculator_once_per_item(customer_client, customer, product, tax, mocker):
    cart = Cart.objects.get(user=customer.user)
    for i in range(2):
        other = Product.objects.create(
            name=f"Rake {i}", slug=f"rake-{i}", sku=f"rake-{i}", price=3, tax=tax, active=True
        )
        CartItem.objects.create(cart=cart, product=other, amount=2)
    spy = mocker.spy(PriceCalculator, "get_price_gross")

    customer_client.get(reverse("lfs_cart"))

    assert spy.call_count == 3
