"""The prices of a product as a guest in the shop's default country sees them (lfs.catalog.guest_prices), computed
without a request of the shop: gross, with the customer tax of the default country."""

import pytest

from lfs.catalog.guest_prices import get_guest_prices
from lfs.catalog.models import Product
from lfs.catalog.settings import CHOICES_YES, PRODUCT_WITH_VARIANTS, VARIANT
from lfs.core.models import Country
from lfs.core.utils import get_default_shop
from lfs.criteria.models import CountryCriterion, Criterion
from lfs.customer_tax.models import CustomerTax
from lfs.tax.models import Tax

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("shop")]


@pytest.fixture
def tax() -> Tax:
    """A tax of 19 percent; the stored prices of the shop fixture (gross price calculator) include it. Guests in the
    shop's default country pay 7 percent instead, guests in another country 20 percent."""
    default_country = get_default_shop().default_country
    other_country = Country.objects.exclude(pk=default_country.pk).first()
    for rate, country in ((7.0, default_country), (20.0, other_country)):
        criterion = CountryCriterion.objects.create(
            content=CustomerTax.objects.create(rate=rate), operator=Criterion.IS_SELECTED
        )
        criterion.value.add(country)
    return Tax.objects.create(rate=19.0)


def test_a_product_for_sale_costs_its_for_sale_price_with_the_tax_of_the_default_country(tax):
    lamp = Product.objects.create(
        name="Lamp", slug="lamp", active=True, tax=tax, price=119.0, for_sale=True, for_sale_price=59.5
    )

    prices = get_guest_prices(lamp)

    assert prices == {"price": pytest.approx(107.0), "for_sale": True, "for_sale_price": pytest.approx(53.5)}


def test_a_product_not_for_sale_has_no_for_sale_price(tax):
    lamp = Product.objects.create(name="Lamp", slug="lamp", active=True, tax=tax, price=119.0, for_sale_price=59.5)

    prices = get_guest_prices(lamp)

    assert prices == {"price": pytest.approx(107.0), "for_sale": False, "for_sale_price": None}


def test_a_product_with_variants_costs_what_its_default_variant_costs(tax):
    vase = Product.objects.create(
        name="Vase", slug="vase", active=True, tax=tax, price=999.0, sub_type=PRODUCT_WITH_VARIANTS
    )
    small = Product.objects.create(
        name="Small",
        slug="small",
        active=True,
        sub_type=VARIANT,
        parent=vase,
        active_price=True,
        price=238.0,
        active_for_sale=CHOICES_YES,
        active_for_sale_price=True,
        for_sale_price=119.0,
    )
    vase.default_variant = small
    vase.save()

    prices = get_guest_prices(vase)

    assert prices == {"price": pytest.approx(214.0), "for_sale": True, "for_sale_price": pytest.approx(107.0)}
