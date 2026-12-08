"""Criteria whose value has several choices (countries, payment and shipping methods) are ticked as checkboxes in the
management's criteria rows: the checked values are stored with Save, no checked value stores none, and the row of a
stored criterion checks exactly its values."""

import re

import pytest
from django.urls import reverse

from lfs.core.models import Country, Shop
from lfs.core.utils import get_default_shop
from lfs.criteria.models import CountryCriterion, Criterion
from lfs.discounts.models import Discount

pytestmark = pytest.mark.django_db

COUNTRY = "lfs.criteria.models.CountryCriterion"


@pytest.fixture
def countries(shop: Shop) -> list[Country]:
    """Three countries the default shop ships to."""
    names = [("de", "Germany"), ("at", "Austria"), ("ch", "Switzerland")]
    countries = [Country.objects.create(code=code, name=name) for code, name in names]
    get_default_shop().shipping_countries.add(*countries)
    return countries


@pytest.fixture
def summer(countries: list[Country]) -> Discount:
    """A discount with a country criterion for Germany."""
    discount = Discount.objects.create(name="Summer", value=10.0)
    criterion = CountryCriterion.objects.create(content=discount, operator=Criterion.IS_SELECTED, position=10)
    criterion.value.add(countries[0])
    return discount


def save(manager, discount: Discount, values: list[int]):
    """Save the discount's criteria form with its country criterion's row and these values checked."""
    row_id = f"ex{discount.get_criteria()[0].id}"
    data = {
        "criterion": [row_id],
        f"type-{row_id}": COUNTRY,
        f"operator-{row_id}": str(Criterion.IS_SELECTED),
        f"value-{row_id}": [str(value) for value in values],
    }
    return manager.post(
        reverse("lfs_manage_discount_criteria", kwargs={"id": discount.id}), data, HTTP_HX_REQUEST="true"
    )


def stored_countries(discount: Discount) -> set[Country]:
    return set(Discount.objects.get(pk=discount.pk).get_criteria()[0].value.all())


def test_saving_stores_exactly_the_checked_values(manager, summer, countries):
    germany, austria, switzerland = countries

    response = save(manager, summer, [austria.id, switzerland.id])

    assert response.status_code == 200
    assert stored_countries(summer) == {austria, switzerland}


def test_saving_with_no_checked_value_stores_none(manager, summer):
    """Unticking every checkbox sends no value at all; the stored values once came back instead."""
    response = save(manager, summer, [])

    assert response.status_code == 200
    assert stored_countries(summer) == set()


def test_the_row_of_a_stored_criterion_checks_exactly_its_values(manager, summer, countries):
    germany, austria, switzerland = countries
    summer.get_criteria()[0].value.add(switzerland)

    html = manager.get(reverse("lfs_manage_discount_criteria", kwargs={"id": summer.id})).content.decode()

    checkboxes = re.findall(r'<input[^>]*type="checkbox"[^>]*name="value-ex\d+"[^>]*>', html)
    values = {int(re.search(r'value="(\d+)"', box).group(1)): " checked" in box for box in checkboxes}
    assert {germany.id, austria.id, switzerland.id} <= values.keys()
    assert {value for value, checked in values.items() if checked} == {germany.id, switzerland.id}
