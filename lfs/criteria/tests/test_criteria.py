"""The criteria that decide which shipping and payment methods, prices and discounts apply, evaluated against real
carts, products, customers and countries: each number criterion with each operator at its boundary, the cart's sum
or maximum against the product's own value, the country of the customer, the selected or valid shipping and payment
method, and an object with several criteria that applies only when all of them hold."""

import pytest
from django.contrib.auth.models import AnonymousUser
from django.contrib.sessions.backends.db import SessionStore
from django.core.cache import cache
from django.core.management import call_command
from django.test import RequestFactory
from django.utils import translation

from lfs.cart import utils as cart_utils
from lfs.cart.models import CartItem
from lfs.catalog.models import Product
from lfs.core.models import Country
from lfs.criteria.models import (
    CartPriceCriterion,
    CombinedLengthAndGirthCriterion,
    CountryCriterion,
    Criterion,
    HeightCriterion,
    LengthCriterion,
    PaymentMethodCriterion,
    ShippingMethodCriterion,
    WeightCriterion,
    WidthCriterion,
)
from lfs.customer import utils as customer_utils
from lfs.payment.models import PaymentMethod
from lfs.shipping.models import ShippingMethod

EQ, LT, LTE, GT, GTE = (
    Criterion.EQUAL,
    Criterion.LESS_THAN,
    Criterion.LESS_THAN_EQUAL,
    Criterion.GREATER_THAN,
    Criterion.GREATER_THAN_EQUAL,
)


@pytest.fixture(autouse=True)
def empty_cache():
    """Start every test with an empty cache: criteria and carts are cached by id, and SQLite hands out the same ids
    again after a test's rollback."""
    cache.clear()


@pytest.fixture
def shop(db):
    """The default shop of LFS's fixture, without its payment and shipping methods."""
    call_command("loaddata", "lfs_shop.xml", verbosity=0)
    PaymentMethod.objects.all().delete()
    ShippingMethod.objects.all().delete()


@pytest.fixture
def request_(shop):
    """A request of an anonymous visitor with a session."""
    request = RequestFactory().get("/")
    request.user = AnonymousUser()
    request.session = SessionStore()
    request.session.save()
    return request


@pytest.fixture
def method(shop) -> PaymentMethod:
    """A payment method to attach criteria to."""
    return PaymentMethod.objects.create(name="Invoice", active=True)


def add_to_cart(request, amount: int = 1, **fields) -> Product:
    """Put ``amount`` pieces of a new product with ``fields`` (price, weight, width, height, length) into the cart."""
    cart = cart_utils.get_cart(request) or cart_utils.create_cart(request)
    n = Product.objects.count()
    product = Product.objects.create(name=f"Product {n}", slug=f"product-{n}", active=True, **fields)
    CartItem.objects.create(cart=cart, product=product, amount=amount)
    return product


def holds(criterion, request, product=None) -> bool:
    """Evaluate ``criterion`` for ``request`` (and ``product``) the way the criteria of an object are evaluated."""
    criterion.request = request
    criterion.product = product
    return criterion.is_valid()


# The cart has a value of 500; for each operator, whether the criterion holds for 499, 500 and 501.
OPERATOR_CASES = [
    (EQ, [False, True, False]),
    (LT, [False, False, True]),
    (LTE, [False, True, True]),
    (GT, [True, False, False]),
    (GTE, [True, True, False]),
]


class TestNumberOperators:
    @pytest.mark.parametrize("operator,expected", OPERATOR_CASES)
    @pytest.mark.parametrize(
        "criterion_class, product_fields",
        [
            (CartPriceCriterion, {"price": 500.0}),
            (WeightCriterion, {"weight": 500.0}),
            (HeightCriterion, {"height": 500.0}),
            (WidthCriterion, {"width": 500.0}),
            (LengthCriterion, {"length": 500.0}),
            (CombinedLengthAndGirthCriterion, {"length": 500.0}),  # 2 × width 0 + 2 × height 0 + length 500
        ],
    )
    def test_each_number_criterion_at_the_boundary(
        self, request_, method, criterion_class, product_fields, operator, expected
    ):
        add_to_cart(request_, **product_fields)

        results = [
            holds(criterion_class.objects.create(content=method, operator=operator, value=v), request_)
            for v in (499, 500, 501)
        ]

        assert results == expected

    @pytest.mark.parametrize(
        "criterion_class", [CartPriceCriterion, WeightCriterion, HeightCriterion, WidthCriterion, LengthCriterion]
    )
    def test_an_operator_that_does_not_compare_numbers_never_holds(self, request_, method, criterion_class):
        add_to_cart(request_, price=500.0, weight=500.0, height=500.0, width=500.0, length=500.0)

        assert not holds(
            criterion_class.objects.create(content=method, operator=Criterion.IS_SELECTED, value=500), request_
        )


class TestCartAgainstProduct:
    def test_cart_price_is_the_cart_total(self, request_, method):
        add_to_cart(request_, price=300.0)
        add_to_cart(request_, price=100.0, amount=2)

        assert holds(CartPriceCriterion.objects.create(content=method, operator=EQ, value=500), request_)

    def test_with_a_product_its_own_price_counts(self, request_, method):
        add_to_cart(request_, price=1000.0)
        lamp = Product.objects.create(name="Lamp", slug="lamp", price=50.0, active=True)

        assert holds(CartPriceCriterion.objects.create(content=method, operator=EQ, value=50), request_, lamp)

    def test_an_empty_cart_is_worth_nothing(self, request_, method):
        assert holds(CartPriceCriterion.objects.create(content=method, operator=EQ, value=0), request_)

    def test_weight_and_height_add_up_over_amounts(self, request_, method):
        add_to_cart(request_, amount=3, weight=2.0, height=10.0)
        add_to_cart(request_, weight=4.0, height=5.0)

        assert holds(WeightCriterion.objects.create(content=method, operator=EQ, value=10), request_)
        assert holds(HeightCriterion.objects.create(content=method, operator=EQ, value=35), request_)

    def test_width_and_length_are_the_largest_item(self, request_, method):
        add_to_cart(request_, amount=3, width=20.0, length=30.0)
        add_to_cart(request_, width=40.0, length=10.0)

        assert holds(WidthCriterion.objects.create(content=method, operator=EQ, value=40), request_)
        assert holds(LengthCriterion.objects.create(content=method, operator=EQ, value=30), request_)

    def test_combined_length_and_girth_of_the_cart(self, request_, method):
        """2 × largest width + 2 × total height + largest length."""
        add_to_cart(request_, width=20.0, height=10.0, length=30.0)
        add_to_cart(request_, width=40.0, height=5.0, length=10.0)

        expected = 2 * 40 + 2 * (10 + 5) + 30
        assert holds(
            CombinedLengthAndGirthCriterion.objects.create(content=method, operator=EQ, value=expected), request_
        )

    def test_combined_length_and_girth_of_a_product(self, request_, method):
        lamp = Product.objects.create(name="Lamp", slug="lamp", width=20.0, height=10.0, length=30.0, active=True)

        criterion = CombinedLengthAndGirthCriterion.objects.create(
            content=method, operator=EQ, value=2 * 20 + 2 * 10 + 30
        )
        assert holds(criterion, request_, lamp)


class TestCountry:
    @pytest.fixture
    def countries(self, shop) -> tuple[Country, Country]:
        """The shop's default country and another one."""
        from lfs.core.utils import get_default_shop

        default = get_default_shop().get_default_country()
        other = Country.objects.exclude(pk=default.pk).first() or Country.objects.create(code="xx", name="Other")
        return default, other

    def test_without_a_choice_the_shops_default_country_counts(self, request_, method, countries):
        default, other = countries
        criterion = CountryCriterion.objects.create(content=method, operator=Criterion.IS_SELECTED)
        criterion.value.set([default])

        assert holds(criterion, request_)

    def test_the_country_of_the_customers_shipping_address_counts(self, request_, method, countries):
        default, other = countries
        customer = customer_utils.get_or_create_customer(request_)
        customer.selected_shipping_address.country = other
        customer.selected_shipping_address.save()
        criterion = CountryCriterion.objects.create(content=method, operator=Criterion.IS_SELECTED)
        criterion.value.set([default])

        assert not holds(criterion, request_)

    def test_is_not_selected_inverts(self, request_, method, countries):
        default, other = countries
        criterion = CountryCriterion.objects.create(content=method, operator=Criterion.IS_NOT_SELECTED)
        criterion.value.set([other])

        assert holds(criterion, request_)


class TestSelectedMethods:
    def test_selected_payment_method(self, request_, shop):
        invoice = PaymentMethod.objects.create(name="Invoice", active=True, priority=1)
        prepayment = PaymentMethod.objects.create(name="Prepayment", active=True, priority=2)
        discount_holder = ShippingMethod.objects.create(name="Standard", active=True)
        customer = customer_utils.get_or_create_customer(request_)
        customer.selected_payment_method = prepayment
        customer.save()

        selected = PaymentMethodCriterion.objects.create(content=discount_holder, operator=Criterion.IS_SELECTED)
        selected.value.set([prepayment])
        not_selected = PaymentMethodCriterion.objects.create(
            content=discount_holder, operator=Criterion.IS_NOT_SELECTED
        )
        not_selected.value.set([invoice])

        assert holds(selected, request_)
        assert holds(not_selected, request_)

    def test_selected_shipping_method(self, request_, shop):
        standard = ShippingMethod.objects.create(name="Standard", active=True, priority=1)
        express = ShippingMethod.objects.create(name="Express", active=True, priority=2)
        payment = PaymentMethod.objects.create(name="Cash on delivery", active=True)
        customer = customer_utils.get_or_create_customer(request_)
        customer.selected_shipping_method = express
        customer.save()

        criterion = ShippingMethodCriterion.objects.create(content=payment, operator=Criterion.IS_SELECTED)
        criterion.value.set([express])
        other = ShippingMethodCriterion.objects.create(content=payment, operator=Criterion.IS_SELECTED)
        other.value.set([standard])

        assert holds(criterion, request_)
        assert not holds(other, request_)

    def test_a_payment_method_is_valid_when_the_named_payment_methods_are(self, request_, shop):
        """A discount only when paying by invoice is possible, which it is only above a cart of 100."""
        invoice = PaymentMethod.objects.create(name="Invoice", active=True)
        CartPriceCriterion.objects.create(content=invoice, operator=GT, value=100)
        holder = ShippingMethod.objects.create(name="Standard", active=True)
        valid = PaymentMethodCriterion.objects.create(content=holder, operator=Criterion.IS_VALID)
        valid.value.set([invoice])
        not_valid = PaymentMethodCriterion.objects.create(content=holder, operator=Criterion.IS_NOT_VALID)
        not_valid.value.set([invoice])

        add_to_cart(request_, price=50.0)
        assert (holds(valid, request_), holds(not_valid, request_)) == (False, True)

        cache.clear()
        add_to_cart(request_, price=80.0)
        assert (holds(valid, request_), holds(not_valid, request_)) == (True, False)

    def test_a_method_cannot_depend_on_which_method_of_its_own_kind_is_selected(self, request_, shop):
        """Choosing a payment method needs the valid payment methods first, so "is selected" never holds there."""
        invoice = PaymentMethod.objects.create(name="Invoice", active=True)
        cod = PaymentMethod.objects.create(name="Cash on delivery", active=True)
        express = ShippingMethod.objects.create(name="Express", active=True)
        customer = customer_utils.get_or_create_customer(request_)
        customer.selected_payment_method, customer.selected_shipping_method = invoice, express
        customer.save()
        on_payment = PaymentMethodCriterion.objects.create(content=cod, operator=Criterion.IS_SELECTED)
        on_payment.value.set([invoice])
        on_shipping = ShippingMethodCriterion.objects.create(content=express, operator=Criterion.IS_SELECTED)
        on_shipping.value.set([express])

        assert (holds(on_payment, request_), holds(on_shipping, request_)) == (False, False)

    def test_is_valid_and_is_not_valid_follow_the_criteria_of_the_named_method(self, request_, shop):
        """Cash on delivery only when express shipping is valid, which it is only above a cart of 100."""
        express = ShippingMethod.objects.create(name="Express", active=True)
        CartPriceCriterion.objects.create(content=express, operator=GT, value=100)
        cod = PaymentMethod.objects.create(name="Cash on delivery", active=True)
        valid = ShippingMethodCriterion.objects.create(content=cod, operator=Criterion.IS_VALID)
        valid.value.set([express])
        not_valid = ShippingMethodCriterion.objects.create(content=cod, operator=Criterion.IS_NOT_VALID)
        not_valid.value.set([express])

        add_to_cart(request_, price=50.0)
        assert (holds(valid, request_), holds(not_valid, request_)) == (False, True)

        cache.clear()
        add_to_cart(request_, price=80.0)
        assert (holds(valid, request_), holds(not_valid, request_)) == (True, False)


class TestSeveralCriteria:
    def test_an_object_applies_only_when_all_its_criteria_hold(self, request_, method):
        """Between 100 and 500: both bounds must hold."""
        CartPriceCriterion.objects.create(content=method, operator=GT, value=100, position=1)
        CartPriceCriterion.objects.create(content=method, operator=LT, value=500, position=2)

        add_to_cart(request_, price=50.0)
        assert not method.is_valid(request_)

        cache.clear()
        add_to_cart(request_, price=250.0)
        assert method.is_valid(request_)

        cache.clear()
        add_to_cart(request_, price=300.0)
        assert not method.is_valid(request_)


class TestSavingCriteria:
    """``save_criteria`` builds the criteria of an object from the management's form; it creates only types that
    LFS_CRITERIA lists, whatever class path the form sends."""

    def post(self, data: dict[str, str]):
        """Return a POST request with ``data``."""
        return RequestFactory().post("/", data)

    def test_saves_a_listed_type(self, method):
        method.save_criteria(
            self.post(
                {
                    "type-1": "lfs.criteria.models.CartPriceCriterion",
                    "operator-1": str(LT),
                    "position-1": "10",
                    "value-1": "500",
                }
            )
        )

        [criterion] = method.get_criteria()
        assert (type(criterion), criterion.operator, criterion.value) == (CartPriceCriterion, LT, 500.0)

    def test_replaces_the_existing_criteria(self, method):
        CartPriceCriterion.objects.create(content=method, operator=GT, value=100, position=1)
        WeightCriterion.objects.create(content=method, operator=GT, value=5, position=2)

        method.save_criteria(
            self.post(
                {
                    "type-1": "lfs.criteria.models.WidthCriterion",
                    "operator-1": str(LT),
                    "position-1": "10",
                    "value-1": "30",
                }
            )
        )

        assert [(type(c), c.value) for c in method.get_criteria()] == [(WidthCriterion, 30.0)]

    def test_an_empty_value_keeps_the_value_the_criterion_had(self, method):
        CartPriceCriterion.objects.create(content=method, operator=GT, value=100, position=10)

        method.save_criteria(
            self.post(
                {
                    "type-1": "lfs.criteria.models.CartPriceCriterion",
                    "operator-1": str(LT),
                    "position-1": "10",
                    "value-1": "",
                }
            )
        )

        [criterion] = method.get_criteria()
        assert (criterion.operator, criterion.value) == (LT, 100.0)

    @pytest.mark.parametrize("entered, stored", [("12,5", 12.5), ("1.234,56", 1234.56), ("abc", 0.0)])
    def test_reads_numbers_as_a_german_manager_types_them(self, method, entered, stored):
        with translation.override("de"):
            method.save_criteria(
                self.post(
                    {
                        "type-1": "lfs.criteria.models.CartPriceCriterion",
                        "operator-1": str(LT),
                        "position-1": "10",
                        "value-1": entered,
                    }
                )
            )

        assert method.get_criteria()[0].value == stored

    def test_saves_the_chosen_countries(self, method):
        de, at = Country.objects.get(code="de"), Country.objects.get(code="at")
        data = {
            "type-1": "lfs.criteria.models.CountryCriterion",
            "operator-1": str(Criterion.IS_SELECTED),
            "position-1": "10",
        }
        request = RequestFactory().post("/", {**data, "value-1": [de.pk, at.pk]})

        method.save_criteria(request)

        assert set(method.get_criteria()[0].value.all()) == {de, at}

    @pytest.mark.parametrize("type_", ["lfs.catalog.models.Product", "lfs.criteria.models.Criterion"])
    def test_ignores_a_type_that_is_not_listed(self, method, type_: str):
        method.save_criteria(self.post({"type-1": type_, "operator-1": "0", "position-1": "10", "value-1": "1"}))

        assert method.get_criteria() == []
        assert not Product.objects.exists()
