"""The Prices tab of a shipping or payment method, tested through real requests as a shop manager: the manager adds
rows, edits them and marks rows for removal on the page, and one save with the save pill stores all of it, or, when a
row is invalid, nothing. Both kinds of method behave the same, so every test runs for both.
"""

import re
from dataclasses import dataclass
from typing import Callable

import pytest
from django.db.models import Model
from django.test import Client
from django.urls import reverse

from lfs.criteria.models import CartPriceCriterion, Criterion
from lfs.payment.models import PaymentMethod, PaymentMethodPrice
from lfs.shipping.models import ShippingMethod, ShippingMethodPrice

pytestmark = pytest.mark.django_db


@dataclass
class Kind:
    """A kind of method with prices: how to create a method and a price of it, and the URL of its Prices tab."""

    create_method: Callable[[], Model]
    price_model: type[Model]
    method_field: str
    url_name: str
    delete_url_name: str

    def method(self) -> Model:
        return self.create_method()

    def price(self, method: Model, price: float, priority: int = 0) -> Model:
        return self.price_model.objects.create(**{self.method_field: method}, price=price, priority=priority)

    def url(self, method: Model) -> str:
        return reverse(self.url_name, kwargs={"id": method.id})

    def delete_url(self, method: Model) -> str:
        return reverse(self.delete_url_name, kwargs={"id": method.id})


@pytest.fixture(
    params=[
        Kind(
            lambda: ShippingMethod.objects.create(name="Express", price=5.0),
            ShippingMethodPrice,
            "shipping_method",
            "lfs_manage_shipping_method_prices",
            "lfs_manage_delete_shipping_method",
        ),
        Kind(
            lambda: PaymentMethod.objects.create(name="Invoice", price=1.0),
            PaymentMethodPrice,
            "payment_method",
            "lfs_manage_payment_method_prices",
            "lfs_manage_delete_payment_method",
        ),
    ],
    ids=["shipping", "payment"],
)
def kind(request) -> Kind:
    return request.param


def stored(method: Model) -> list[tuple[float, int]]:
    """The prices of ``method`` as (price, priority), in the order they are tested."""
    return [(p.price, p.priority) for p in method.prices.all()]


def test_the_tab_adds_and_removes_prices_only_on_the_page(manager: Client, kind: Kind) -> None:
    """Catches "Add Price" or a delete button that stores at once instead of staging a row for the save pill."""
    method = kind.method()
    kind.price(method, 2.0)

    html = manager.get(kind.url(method)).content.decode()

    assert "add_price" not in html
    assert 'name="action"' not in html
    assert "Update Prices" not in html
    assert '<template id="new-price-row">' in html
    assert 'class="lfs-action-bar"' in html


def test_one_save_stores_new_and_changed_prices_and_deletes_the_marked_ones(manager: Client, kind: Kind) -> None:
    """Catches a save that stores only part of the staged changes, or keeps the old priorities instead of renumbering
    them in the order of the priorities sent."""
    method = kind.method()
    keep = kind.price(method, 1.0, priority=10)
    remove = kind.price(method, 2.0, priority=20)

    response = manager.post(
        kind.url(method),
        {
            f"price-{keep.id}": "3.50",
            f"priority-{keep.id}": "40",
            "remove_price": [str(remove.id)],
            "new_price": ["4", "0"],
            "new_priority": ["30", "5"],
        },
        follow=True,
    )

    assert response.redirect_chain == [(kind.url(method), 302)]
    assert stored(method) == [(0.0, 10), (4.0, 20), (3.5, 30)]
    assert not kind.price_model.objects.filter(pk=remove.pk).exists()
    assert [str(m) for m in response.context["messages"]] == ["Prices have been saved."]


@pytest.mark.parametrize(
    "field, value, error",
    [
        ("price", "", "This field is required."),
        ("price", "abc", "Enter a number."),
        ("price", "-1", "Ensure this value is greater than or equal to 0."),
        ("price", "inf", "Enter a number."),
        ("priority", "1.5", "Enter a whole number."),
        ("priority", "", "This field is required."),
    ],
)
def test_an_invalid_new_row_stores_nothing_and_shows_the_error_at_the_row(
    manager: Client, kind: Kind, field: str, value: str, error: str
) -> None:
    """Catches a save that stores the valid rows (or deletes the marked ones) although another row is invalid, or that
    turns an invalid value into 0 silently as the old tab did."""
    method = kind.method()
    changed = kind.price(method, 1.0, priority=10)
    marked = kind.price(method, 2.0, priority=20)
    new_row = {"price": "4", "priority": "30", field: value}

    response = manager.post(
        kind.url(method),
        {
            f"price-{changed.id}": "9",
            f"priority-{changed.id}": "10",
            "remove_price": [str(marked.id)],
            "new_price": [new_row["price"]],
            "new_priority": [new_row["priority"]],
        },
    )

    assert response.status_code == 200
    assert stored(method) == [(1.0, 10), (2.0, 20)]
    html = response.content.decode()
    assert error in html
    assert "is-invalid" in html
    # The page keeps what the manager sent: the changed value, the mark and the new row.
    assert 'value="9"' in html
    assert f'name="remove_price" value="{marked.id}" class="d-none" tabindex="-1" checked' in html
    assert html.count("<tr data-price-row data-new") == 2  # the row sent and the template for "Add Price"


def test_an_invalid_stored_row_shows_the_error_at_that_row(manager: Client, kind: Kind) -> None:
    """Catches an error shown at the wrong row or not at all, while the other row's value is kept as sent."""
    method = kind.method()
    first = kind.price(method, 1.0, priority=10)
    second = kind.price(method, 2.0, priority=20)

    response = manager.post(
        kind.url(method),
        {
            f"price-{first.id}": "5",
            f"priority-{first.id}": "10",
            f"price-{second.id}": "-3",
            f"priority-{second.id}": "20",
        },
    )

    assert stored(method) == [(1.0, 10), (2.0, 20)]
    html = response.content.decode()
    first_row = html[html.index(f'id="price-row-{first.id}"') : html.index(f'id="price-row-{second.id}"')]
    second_row = html[html.index(f'id="price-row-{second.id}"') : html.index("</tbody>")]
    assert "is-invalid" not in first_row
    assert 'value="5"' in first_row
    assert "is-invalid" in second_row
    assert "Ensure this value is greater than or equal to 0." in second_row


def test_a_price_marked_for_removal_does_not_open_its_criteria(manager: Client, kind: Kind) -> None:
    """Catches the criteria of a price that the next save deletes being editable, after a refused save that shows the
    price still marked for removal."""
    method = kind.method()
    marked = kind.price(method, 1.0, priority=10)
    kept = kind.price(method, 2.0, priority=20)

    response = manager.post(
        kind.url(method),
        {"remove_price": [str(marked.id)], f"price-{kept.id}": "-1", f"priority-{kept.id}": "20"},
    )

    html = response.content.decode()
    marked_row = html[html.index(f'id="price-row-{marked.id}"') : html.index(f'id="price-row-{kept.id}"')]
    kept_row = html[html.index(f'id="price-row-{kept.id}"') : html.index("</tbody>")]
    edit_button = re.compile(r"<button[^>]*data-edit-criteria[^>]*>")
    assert re.search(r"\sdisabled\b", edit_button.search(marked_row).group())
    assert not re.search(r"\sdisabled\b", edit_button.search(kept_row).group())


def test_a_removed_row_is_not_validated(manager: Client, kind: Kind) -> None:
    """Catches a save refused for the values of a row the manager is deleting anyway."""
    method = kind.method()
    remove = kind.price(method, 2.0, priority=10)

    manager.post(kind.url(method), {f"price-{remove.id}": "-1", "remove_price": [str(remove.id)]})

    assert stored(method) == []


def test_saving_keeps_the_criteria_of_a_changed_price(manager: Client, kind: Kind) -> None:
    """Catches a save that replaces a stored price by a new one, which would lose the price's criteria."""
    method = kind.method()
    price = kind.price(method, 1.0, priority=10)
    CartPriceCriterion.objects.create(content=price, operator=CartPriceCriterion.GREATER_THAN, value=50)

    manager.post(kind.url(method), {f"price-{price.id}": "2", f"priority-{price.id}": "10"})

    price.refresh_from_db()
    assert price.price == 2.0
    [criterion] = price.get_criteria()
    assert criterion.value == 50


def test_removing_a_price_deletes_its_criteria_and_keeps_those_of_the_others(manager: Client, kind: Kind) -> None:
    """Catches criteria left in the database without their price, as deleting a price did before LFS 1.18.6."""
    method = kind.method()
    removed = kind.price(method, 1.0, priority=10)
    kept = kind.price(method, 2.0, priority=20)
    CartPriceCriterion.objects.create(content=removed, operator=CartPriceCriterion.GREATER_THAN, value=50)
    CartPriceCriterion.objects.create(content=kept, operator=CartPriceCriterion.GREATER_THAN, value=80)

    manager.post(
        kind.url(method), {"remove_price": [str(removed.id)], f"price-{kept.id}": "2", f"priority-{kept.id}": "20"}
    )

    assert [criterion.value for criterion in CartPriceCriterion.objects.all()] == [80]
    assert Criterion.objects.count() == 1


def test_deleting_a_method_deletes_the_criteria_of_its_prices(manager: Client, kind: Kind) -> None:
    """Catches criteria left in the database when a method is deleted with its prices."""
    method = kind.method()
    price = kind.price(method, 1.0)
    CartPriceCriterion.objects.create(content=price, operator=CartPriceCriterion.GREATER_THAN, value=50)

    manager.post(kind.delete_url(method))

    assert not kind.price_model.objects.exists()
    assert not Criterion.objects.exists() and not CartPriceCriterion.objects.exists()


def test_shows_the_stored_prices_with_two_decimals_and_their_criteria(manager: Client, kind: Kind) -> None:
    """Catches the rows losing the stored values or the criteria shown next to them."""
    method = kind.method()
    price = kind.price(method, 2.5, priority=10)
    CartPriceCriterion.objects.create(content=price, operator=CartPriceCriterion.GREATER_THAN, value=50)

    html = manager.get(kind.url(method)).content.decode()

    assert f'name="price-{price.id}" value="2.50"' in html
    assert f'name="priority-{price.id}" value="10"' in html
    assert "Cart price" in html
