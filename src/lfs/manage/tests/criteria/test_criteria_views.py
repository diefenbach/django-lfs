"""The criteria rows of the management (used on shipping and payment methods, their prices and discounts), tested
through real requests as a shop manager: a new row shows the first criterion type, changing the type shows that
type's row and keeps the row's id, only types listed in LFS_CRITERIA are accepted, and a row added on the page is
marked new."""

import re

import pytest
from django.urls import reverse

from lfs.settings import lfs_setting

pytestmark = pytest.mark.django_db

COUNTRY = "lfs.criteria.models.CountryCriterion"


def selected_type(html: str) -> str:
    """Return the criterion type selected in a rendered criterion row."""
    return re.search(r'<option selected="selected" value="([^"]+)">', html).group(1)


def test_a_new_row_shows_the_first_criterion_type(manager, settings):
    html = manager.get(reverse("lfs_manage_add_criterion")).content.decode()

    assert selected_type(html) == "lfs.criteria.models.CartPriceCriterion"
    assert re.search(r'name="operator-[0-9a-f]+"', html) and re.search(r'name="value-[0-9a-f]+"', html)


def test_changing_the_type_shows_that_types_row(manager):
    html = manager.post(
        reverse("lfs_manage_change_criterion_form"), {"type": COUNTRY, "criterion_id": "a1"}
    ).content.decode()

    assert selected_type(html) == COUNTRY


@pytest.mark.parametrize("type_", ["lfs.catalog.models.Product", "os.system", "price", ""])
def test_changing_to_a_type_not_in_lfs_criteria_is_refused(manager, type_: str):
    response = manager.post(reverse("lfs_manage_change_criterion_form"), {"type": type_, "criterion_id": "a1"})

    assert response.status_code == 400


def test_changing_the_type_keeps_the_row_so_it_stays_in_the_saved_order(manager):
    html = manager.post(
        reverse("lfs_manage_change_criterion_form"), {"type": COUNTRY, "criterion_id": "ex7"}
    ).content.decode()

    assert 'name="criterion" value="ex7"' in html
    assert 'name="type-ex7"' in html


@pytest.mark.parametrize("row_id", ['1"});alert(1)//', "ex 7", ""])
def test_changing_the_type_of_a_row_with_an_invalid_id_is_refused(manager, row_id: str):
    response = manager.post(reverse("lfs_manage_change_criterion_form"), {"type": COUNTRY, "criterion_id": row_id})

    assert response.status_code == 400


def test_a_new_row_is_marked_new_and_a_stored_one_is_not(manager):
    from lfs.criteria.models import CartPriceCriterion
    from lfs.discounts.models import Discount

    new = manager.get(reverse("lfs_manage_add_criterion")).content.decode()
    summer = Discount.objects.create(name="Summer", value=10.0)
    CartPriceCriterion.objects.create(content=summer, operator=CartPriceCriterion.GREATER_THAN, value=50)
    tab = manager.get(reverse("lfs_manage_discount_criteria", kwargs={"id": summer.id})).content.decode()

    assert re.search(r"<tr[^>]* data-new", new)
    assert re.search(r'<tr class="criterion"', tab) and not re.search(r"<tr[^>]* data-new", tab)


def test_a_row_changed_to_a_country_criterion_has_no_country_selected(manager, shop):
    """The form of the new type is rendered from an unsaved criterion; it once took pk 1 and showed the countries of
    the stored criterion 1."""
    from lfs.core.models import Country
    from lfs.core.utils import get_default_shop
    from lfs.criteria.models import CountryCriterion
    from lfs.discounts.models import Discount

    germany = Country.objects.create(code="de", name="Germany")
    # The shop the view takes; another shop may exist when a session fixture of other tests created one.
    get_default_shop().shipping_countries.add(germany)
    stored = CountryCriterion.objects.create(pk=1, content=Discount.objects.create(name="Summer", value=1.0))
    stored.value.add(germany)

    html = manager.post(
        reverse("lfs_manage_change_criterion_form"), {"type": COUNTRY, "criterion_id": "a1"}
    ).content.decode()

    assert f'value="{germany.id}"' in html
    assert "checked" not in html.split('name="value-a1"')[1]


@pytest.mark.parametrize("type_", [entry[0] for entry in lfs_setting("LFS_CRITERIA")])
def test_a_row_can_be_changed_to_every_criterion_type(manager, type_: str):
    html = manager.post(reverse("lfs_manage_change_criterion_form"), {"type": type_, "criterion_id": "a1"})

    assert selected_type(html.content.decode()) == type_
