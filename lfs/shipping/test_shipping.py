"""Shipping: which shipping methods a customer may choose, the one selected, what it costs (gross, net, with a
customer tax) and the delivery time a product or cart item shows."""

import datetime

import pytest
from django.contrib.auth.models import AnonymousUser
from django.contrib.sessions.backends.db import SessionStore
from django.core.cache import cache
from django.core.management import call_command
from django.test import RequestFactory

from lfs.cart import utils as cart_utils
from lfs.cart.models import CartItem
from lfs.catalog.models import DeliveryTime, Product
from lfs.catalog.settings import (
    DELIVERY_TIME_UNIT_DAYS,
    DELIVERY_TIME_UNIT_WEEKS,
    PRODUCT_WITH_VARIANTS,
    VARIANT,
)
from lfs.core.models import Country
from lfs.core.utils import get_default_shop
from lfs.criteria.models import CartPriceCriterion, CountryCriterion, Criterion, WeightCriterion
from lfs.criteria.settings import GREATER_THAN, LESS_THAN
from lfs.customer import utils as customer_utils
from lfs.customer_tax.models import CustomerTax
from lfs.shipping import utils
from lfs.shipping.models import ShippingMethod, ShippingMethodPrice
from lfs.tax.models import Tax

pytestmark = pytest.mark.django_db

GROSS = "lfs.shipping.calculator.GrossShippingMethodPriceCalculator"
NET = "lfs.shipping.calculator.NetShippingMethodPriceCalculator"


@pytest.fixture(autouse=True)
def shop():
    """LFS's default shop; the cache is emptied as carts, criteria and shipping methods are cached by id."""
    cache.clear()
    call_command("loaddata", "lfs_shop.xml", verbosity=0)


@pytest.fixture
def request_():
    request = RequestFactory().get("/")
    request.user = AnonymousUser()
    request.session = SessionStore()
    request.session.save()
    return request


def days(min_, max_):
    return DeliveryTime.objects.create(min=min_, max=max_, unit=DELIVERY_TIME_UNIT_DAYS)


@pytest.fixture
def standard():
    return ShippingMethod.objects.create(name="Standard", active=True, price=4, priority=1, delivery_time=days(3, 4))


@pytest.fixture
def express():
    return ShippingMethod.objects.create(name="Express", active=True, price=9, priority=2, delivery_time=days(1, 2))


def fill_cart(request, product, amount=1):
    cart = cart_utils.get_or_create_cart(request)
    CartItem.objects.create(cart=cart, product=product, amount=amount)
    cache.clear()
    return cart


def times(delivery_time):
    return (delivery_time.min, delivery_time.max, delivery_time.unit)


class TestValidShippingMethods:
    def test_only_active_methods_whose_criteria_hold_are_valid(self, request_, standard, express):
        ShippingMethod.objects.create(name="Off", active=False)
        CartPriceCriterion.objects.create(content=express, value=10.0, operator=GREATER_THAN)
        assert utils.get_valid_shipping_methods(request_) == [standard]

        fill_cart(request_, Product.objects.create(name="Spade", slug="spade", price=20, active=True))

        assert utils.get_valid_shipping_methods(request_) == [standard, express]

    def test_a_method_added_or_deactivated_later_is_seen(self, request_, standard):
        assert utils.get_valid_shipping_methods(request_) == [standard]

        express = ShippingMethod.objects.create(name="Express", active=True, priority=2)
        assert utils.get_valid_shipping_methods(request_) == [standard, express]

        standard.active = False
        standard.save()
        assert utils.get_valid_shipping_methods(request_) == [express]

        express.delete()
        assert utils.get_valid_shipping_methods(request_) == []

    def test_the_first_valid_method_for_a_product_follows_its_weight(self, request_, standard, express):
        WeightCriterion.objects.create(content=standard, value=10.0, operator=LESS_THAN)
        WeightCriterion.objects.create(content=express, value=10.0, operator=GREATER_THAN)
        light = Product.objects.create(name="Light", slug="light", weight=6)
        heavy = Product.objects.create(name="Heavy", slug="heavy", weight=12)

        assert utils.get_first_valid_shipping_method(request_, light) == standard
        assert utils.get_first_valid_shipping_method(request_, heavy) == express


class TestSelectedShippingMethod:
    def test_the_customers_choice_or_else_the_default(self, request_, standard, express):
        assert utils.get_selected_shipping_method(request_) == standard

        customer = customer_utils.get_or_create_customer(request_)
        customer.selected_shipping_method = express
        customer.save()

        assert utils.get_selected_shipping_method(request_) == express

    def test_an_invalid_choice_is_replaced_by_the_default(self, request_, standard, express):
        customer = customer_utils.get_or_create_customer(request_)
        customer.selected_shipping_method = express
        customer.save()
        CartPriceCriterion.objects.create(content=express, value=10.0, operator=GREATER_THAN)

        utils.update_to_valid_shipping_method(request_, customer, save=True)

        customer.refresh_from_db()
        assert customer.selected_shipping_method == standard

    def test_a_valid_choice_is_kept(self, request_, standard, express):
        customer = customer_utils.get_or_create_customer(request_)
        customer.selected_shipping_method = express

        utils.update_to_valid_shipping_method(request_, customer)

        assert customer.selected_shipping_method == express


class TestShippingCountry:
    def test_the_shipping_address_then_the_selected_country_then_the_shops(self, request_):
        assert utils.get_selected_shipping_country(request_).code == "de"

        customer = customer_utils.get_or_create_customer(request_)
        customer.selected_shipping_address.country = Country.objects.get(code="at")
        customer.selected_shipping_address.save()
        assert utils.get_selected_shipping_country(request_).code == "at"

        customer.selected_shipping_address = None
        customer.selected_country = Country.objects.get(code="us")
        assert utils.get_selected_shipping_country(request_).code == "us"


class TestShippingCosts:
    def test_without_shipping_method_nothing_is_charged(self, request_):
        assert utils.get_shipping_costs(request_, None) == {"price_net": 0.0, "price_gross": 0.0, "tax": 0.0}

    def test_the_first_valid_additional_price_or_else_the_methods_price(self, request_, standard):
        price = ShippingMethodPrice.objects.create(shipping_method=standard, price=2)
        CartPriceCriterion.objects.create(content=price, value=10.0, operator=GREATER_THAN)
        assert utils.get_shipping_costs(request_, standard)["price_gross"] == 4

        fill_cart(request_, Product.objects.create(name="Spade", slug="spade", price=20, active=True))

        assert utils.get_shipping_costs(request_, standard)["price_gross"] == 2

    def test_a_gross_price_contains_the_tax(self, request_):
        method = ShippingMethod.objects.create(
            name="Standard", active=True, price=11.9, tax=Tax.objects.create(rate=19), price_calculator=GROSS
        )

        costs = utils.get_shipping_costs(request_, method)

        assert costs["price_gross"] == 11.9
        assert costs["price_net"] == pytest.approx(10)
        assert costs["tax"] == pytest.approx(1.9)

    def test_a_net_price_gets_the_tax_added(self, request_):
        method = ShippingMethod.objects.create(
            name="Standard", active=True, price=10, tax=Tax.objects.create(rate=19), price_calculator=NET
        )

        costs = utils.get_shipping_costs(request_, method)

        assert costs["price_net"] == 10
        assert costs["price_gross"] == pytest.approx(11.9)
        assert costs["tax"] == pytest.approx(1.9)

    def test_a_customer_tax_of_the_shipping_country_replaces_the_methods_tax(self, request_):
        method = ShippingMethod.objects.create(
            name="Standard", active=True, price=10, tax=Tax.objects.create(rate=19), price_calculator=NET
        )
        us_tax = CustomerTax.objects.create(rate=10.0)
        CountryCriterion.objects.create(content=us_tax, operator=Criterion.IS_SELECTED).value.add(
            Country.objects.get(code="us")
        )
        customer = customer_utils.get_or_create_customer(request_)
        customer.selected_shipping_address.country = Country.objects.get(code="us")
        customer.selected_shipping_address.save()

        assert utils.get_shipping_costs(request_, method)["price_gross"] == pytest.approx(11)


class TestDeliveryTime:
    def test_a_manual_delivery_time_of_the_product_comes_first(self, request_, standard):
        product = Product.objects.create(
            name="Spade", slug="spade", manual_delivery_time=True, delivery_time=days(5, 6)
        )

        assert times(utils.get_product_delivery_time(request_, product)) == (5, 6, DELIVERY_TIME_UNIT_DAYS)

    def test_otherwise_that_of_the_first_valid_shipping_method_for_the_product(self, request_, standard, express):
        WeightCriterion.objects.create(content=standard, value=10.0, operator=GREATER_THAN)
        light = Product.objects.create(name="Light", slug="light", weight=6)

        assert times(utils.get_product_delivery_time(request_, light)) == (1, 2, DELIVERY_TIME_UNIT_DAYS)

    def test_without_shipping_method_the_shops_delivery_time_or_one_to_two_days(self, request_):
        product = Product.objects.create(name="Spade", slug="spade")
        assert times(utils.get_product_delivery_time(request_, product)) == (1, 2, DELIVERY_TIME_UNIT_DAYS)

        shop = get_default_shop()
        shop.delivery_time = days(7, 9)
        shop.save()
        del request_.shop  # the shop is kept on the request; a new request reads it again

        assert times(utils.get_product_delivery_time(request_, product)) == (7, 9, DELIVERY_TIME_UNIT_DAYS)

    def test_a_product_out_of_stock_adds_the_rest_of_its_order_time(self, request_, standard):
        product = Product.objects.create(
            name="Spade",
            slug="spade",
            stock_amount=0,
            order_time=DeliveryTime.objects.create(min=1, max=2, unit=DELIVERY_TIME_UNIT_WEEKS),
            ordered_at=datetime.date.today() - datetime.timedelta(days=7),
        )

        # 3-4 days of the shipping method plus what is left of 1-2 weeks after one week (0-1 week), that is
        # 72-264 hours, shown in weeks and rounded.
        assert times(utils.get_product_delivery_time(request_, product)) == (0, 2, DELIVERY_TIME_UNIT_WEEKS)

    def test_a_product_with_variants_shows_the_delivery_time_of_its_default_variant(self, request_, standard):
        parent = Product.objects.create(name="Shirt", slug="shirt", sub_type=PRODUCT_WITH_VARIANTS)
        variant = Product.objects.create(
            name="S",
            slug="shirt-s",
            parent=parent,
            sub_type=VARIANT,
            active=True,
            manual_delivery_time=True,
            delivery_time=days(8, 9),
        )
        parent.default_variant = variant
        parent.save()

        assert times(utils.get_product_delivery_time(request_, parent)) == (8, 9, DELIVERY_TIME_UNIT_DAYS)

    def test_in_the_cart_the_selected_method_counts_if_it_is_valid_for_the_product(self, request_, standard, express):
        light = Product.objects.create(name="Light", slug="light", weight=6)
        customer = customer_utils.get_or_create_customer(request_)
        customer.selected_shipping_method = express
        customer.save()

        assert times(utils.get_product_delivery_time(request_, light, for_cart=True)) == (1, 2, DELIVERY_TIME_UNIT_DAYS)

        WeightCriterion.objects.create(content=express, value=10.0, operator=GREATER_THAN)
        cache.clear()

        assert times(utils.get_product_delivery_time(request_, light, for_cart=True)) == (3, 4, DELIVERY_TIME_UNIT_DAYS)

    def test_get_delivery_time_tells_whether_the_product_is_deliverable(self, request_, standard):
        product = Product.objects.create(name="Spade", slug="spade", deliverable=False)

        result = utils.get_delivery_time(request_, product)

        assert result["deliverable"] is False
        assert times(result["delivery_time"]) == (3, 4, DELIVERY_TIME_UNIT_DAYS)
