"""The prices of a product as the price calculators give them since LFS 2.0: Decimals rounded to cents by the rule of
``lfs.core.money``, so the product page, the category list and the cart show the same unit price.

A price calculator written for LFS 1.x that still returns floats keeps working: LFS converts its result where it calls
it and warns."""

import warnings
from decimal import Decimal

import pytest
from django.urls import reverse

from lfs.cart.models import Cart, CartItem
from lfs.catalog.models import Category, Product
from lfs.catalog.settings import CHOICES_YES
from lfs.customer_tax.models import CustomerTax
from lfs.gross_price.calculator import GrossPriceCalculator
from lfs.tax.models import Tax

pytestmark = pytest.mark.django_db

GROSS = "lfs.gross_price.calculator.GrossPriceCalculator"
NET = "lfs.net_price.calculator.NetPriceCalculator"
FLOAT_CALCULATOR = "lfs.catalog.tests.test_price_calculators.FloatPriceCalculator"


class FloatPriceCalculator(GrossPriceCalculator):
    """A calculator written for LFS 1.x, like lfs-bulk-prices 1.x: its stored price is a float with a half cent."""

    def get_price(self, with_properties: bool = True, amount: float = 1) -> float:  # type: ignore[override]
        return 15.325


def create_product(price: float, calculator: str = GROSS, rate: float = 19, **fields) -> Product:
    return Product.objects.create(
        name="Board",
        slug="board",
        sku="sku-board",
        price=price,
        tax=Tax.objects.get_or_create(rate=rate)[0],
        price_calculator=calculator,
        active=True,
        **fields,
    )


@pytest.mark.parametrize(
    ("calculator", "price", "expected_net", "expected_gross"),
    [
        # 2.50 net + 19 % = 2.975, a float 2.97499...: the product page showed 2.97, the cart 2.98.
        (NET, 2.50, "2.50", "2.98"),
        # 0.05 net + 19 % = 0.0595
        (NET, 0.05, "0.05", "0.06"),
        # 1.00 gross = 0.8403 net + 0.1597 tax: the net price is gross minus the rounded tax, as in the cart.
        (GROSS, 1.00, "0.84", "1.00"),
        # A stored price with a half cent is rounded before taxes are calculated.
        (GROSS, 15.325, "12.88", "15.33"),
    ],
)
def test_the_prices_of_a_product_are_decimals_rounded_to_cents(
    shop, request_, calculator, price, expected_net, expected_gross
):
    product = create_product(price, calculator)

    prices = {
        "net": product.get_price_net(request_),
        "gross": product.get_price_gross(request_),
        "standard_net": product.get_standard_price_net(request_),
        "standard_gross": product.get_standard_price_gross(request_),
        "tax": product.get_tax(request_),
    }

    expected = {
        "net": Decimal(expected_net),
        "gross": Decimal(expected_gross),
        "standard_net": Decimal(expected_net),
        "standard_gross": Decimal(expected_gross),
        "tax": Decimal(expected_gross) - Decimal(expected_net),
    }
    assert prices == expected
    assert all(type(value) is Decimal for value in prices.values())


def test_the_sale_prices_are_rounded_like_the_price(shop, request_):
    product = create_product(3.00, NET, for_sale=True, for_sale_price=2.50)

    assert product.get_for_sale_price(request_) == Decimal("2.50")
    assert product.get_for_sale_price_gross(request_) == Decimal("2.98")
    assert product.get_price_gross(request_) == Decimal("2.98")
    assert product.get_standard_price_gross(request_) == Decimal("3.57")


def test_a_customer_tax_changes_the_gross_price_of_a_gross_price(shop, request_):
    """A customer tax of 7 % instead of the product's 19 %: 11.90 gross is 10.00 net, plus 7 % = 10.70."""
    product = create_product(11.90, GROSS)
    CustomerTax.objects.create(rate=7)

    assert product.get_tax_rate(request_) == Decimal("7")
    assert product.get_price_net(request_) == Decimal("10.00")
    assert product.get_price_gross(request_) == Decimal("10.70")


def test_the_base_price_is_the_rounded_price_per_base_unit(shop, request_):
    """2.98 gross for 0.75 l is 3.9733 per l."""
    product = create_product(2.50, NET, active_base_price=CHOICES_YES, base_price_amount=0.75, base_price_unit="l")

    assert product.get_base_price_gross(request_) == Decimal("3.97")
    assert product.get_base_price_net(request_) == Decimal("3.33")


def test_a_product_without_base_price_amount_has_a_base_price_of_zero(shop, request_):
    product = create_product(2.50, NET, base_price_amount=0)

    assert product.get_base_price_gross(request_) == Decimal("0.00")


def test_the_packing_price_is_the_rounded_price_of_one_pack(shop, request_):
    """12.95 per m² in packs of 1.3 m² is 16.835 per pack, a float 16.834999..."""
    product = create_product(12.95, GROSS, active_packing_unit=CHOICES_YES, packing_unit=1.3)

    assert product.get_base_packing_price_gross(request_) == Decimal("16.84")


def test_the_cheapest_variant_price_is_a_rounded_decimal(shop, request_):
    parent = create_product(0, NET, sub_type="1")
    for i, price in enumerate([2.50, 3.00]):
        Product.objects.create(
            name=f"Variant {i}",
            slug=f"variant-{i}",
            parent=parent,
            sub_type="2",
            price=price,
            active=True,
            active_price=True,
        )

    assert parent.get_cheapest_price_gross(request_) == {"price": Decimal("2.98"), "starting_from": True}


@pytest.mark.filterwarnings("ignore::DeprecationWarning")
def test_the_product_page_shows_the_unit_price_of_the_cart(shop, client):
    """A calculator's 15.325 is a float 15.32499..., which the product page showed as 15.32 and the cart as 15.33.
    (A stored price holds whole cents; half cents come from calculators such as bulk prices.)"""
    product = create_product(15.32, FLOAT_CALCULATOR)
    cart = Cart.objects.create(session=client.session.session_key)
    CartItem.objects.create(cart=cart, product=product, amount=1)

    product_page = client.get(product.get_absolute_url()).content.decode()
    cart_page = client.get(reverse("lfs_cart")).content.decode()

    assert "15.33 EUR" in product_page
    assert "15.32 EUR" not in product_page
    assert '"price": "15.33"' in product_page  # JSON-LD
    assert "15.33 EUR" in cart_page


@pytest.mark.filterwarnings("ignore::DeprecationWarning")
def test_the_category_page_shows_the_rounded_price(shop, client):
    """A calculator's 15.325 is a float 15.32499..., which the category page showed as 15.32 and the cart as
    15.33."""
    product = create_product(15.32, FLOAT_CALCULATOR)
    Category.objects.create(name="Boards", slug="boards").products.add(product)

    page = client.get(reverse("lfs_category", kwargs={"slug": "boards"})).content.decode()

    assert "15.33 EUR" in page
    assert "15.32 EUR" not in page


def test_a_calculator_that_returns_floats_works_with_a_deprecation_warning(shop, request_):
    product = create_product(15.325, FLOAT_CALCULATOR)

    with pytest.warns(DeprecationWarning, match="FloatPriceCalculator.get_price returned float"):
        assert product.get_price(request_) == Decimal("15.33")
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", DeprecationWarning)
        assert product.get_price_gross(request_) == Decimal("15.33")
        assert product.get_price_net(request_) == Decimal("12.88")
