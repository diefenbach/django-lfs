"""Number fields of the management are number inputs (type=number), which the browser shows in its language and sends
with a point; the criterion value follows that rule like the price and quantity fields, in a German shop too."""

import re

import pytest
from django.urls import reverse

from lfs.criteria.models import CartPriceCriterion, Criterion
from lfs.discounts.models import Discount

pytestmark = pytest.mark.django_db

CART_PRICE = "lfs.criteria.models.CartPriceCriterion"


@pytest.fixture
def summer(db) -> Discount:
    return Discount.objects.create(name="Summer", value=10.0)


def test_the_value_of_a_criterion_is_a_number_input_with_a_point(manager, settings, summer):
    settings.LANGUAGE_CODE = "de"
    criterion = CartPriceCriterion.objects.create(content=summer, operator=Criterion.GREATER_THAN, value=10.5)

    html = manager.get(reverse("lfs_manage_discount_criteria", kwargs={"id": summer.id})).content.decode()

    field = re.search(rf'<input[^>]*name="value-ex{criterion.id}"[^>]*>', html).group(0)
    assert 'type="number"' in field
    assert 'value="10.50"' in field  # a cart price, stored with two decimal places


def test_a_value_sent_with_a_point_is_stored_as_typed_in_a_german_shop(manager, settings, summer):
    """The number input sends "2.5" where the text input used to send "2,5"; in German the point is no decimal
    separator, the criterion must read it as one all the same."""
    settings.LANGUAGE_CODE = "de"

    manager.post(
        reverse("lfs_manage_discount_criteria", kwargs={"id": summer.id}),
        {"criterion": "a1", "type-a1": CART_PRICE, "operator-a1": str(Criterion.GREATER_THAN), "value-a1": "2.5"},
    )

    assert [c.value for c in Discount.objects.get(pk=summer.pk).get_criteria()] == [2.5]
