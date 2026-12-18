"""A shop manager edits the prices of a shipping or payment method on its Prices tab in the browser: "Add Price" and
the trash button only change the page, the save pill stores all of it in one go, and Cancel brings back the stored
prices. Both kinds of method behave the same."""

import re
from typing import Callable

import pytest
from django.db.models import Model
from playwright.sync_api import Locator, Page, expect

from lfs.payment.models import PaymentMethod, PaymentMethodPrice
from lfs.shipping.models import ShippingMethod, ShippingMethodPrice


def a_shipping_method_with_a_price() -> Model:
    method = ShippingMethod.objects.create(name="Express", price=5.0)
    ShippingMethodPrice.objects.create(shipping_method=method, price=2.0, priority=10)
    return method


def a_payment_method_with_a_price() -> Model:
    method = PaymentMethod.objects.create(name="Invoice", price=1.0)
    PaymentMethodPrice.objects.create(payment_method=method, price=2.0, priority=10)
    return method


@pytest.fixture(
    params=[
        (a_shipping_method_with_a_price, "/manage/shipping-method/{}/prices/"),
        (a_payment_method_with_a_price, "/manage/payment-method/{}/prices/"),
    ],
    ids=["shipping", "payment"],
)
def method_and_url(request, shop) -> tuple[Model, str]:
    """A method with the price 2.00 (priority 10), and the URL of its Prices tab."""
    create: Callable[[], Model] = request.param[0]
    method = create()
    return method, request.param[1].format(method.id)


def stored(method: Model) -> list[tuple[float, int]]:
    return [(p.price, p.priority) for p in method.prices.all()]


def rows(page: Page) -> Locator:
    return page.locator("#prices [data-price-row]")


def test_added_rows_stay_on_the_page_until_cancel_brings_back_the_stored_prices(
    manager_page: Page, method_and_url: tuple[Model, str]
) -> None:
    method, url = method_and_url
    manager_page.goto(url)
    pill = manager_page.locator(".lfs-action-bar")
    expect(pill).to_be_hidden()

    manager_page.get_by_role("button", name="Add Price").click()

    expect(rows(manager_page)).to_have_count(2)
    expect(rows(manager_page).nth(1).get_by_label("Priority")).to_have_value("20")
    expect(pill).to_be_visible()
    assert stored(method) == [(2.0, 10)]

    pill.get_by_role("link", name="Cancel").click()

    expect(rows(manager_page)).to_have_count(1)
    expect(pill).to_be_hidden()
    assert stored(method) == [(2.0, 10)]


def test_one_save_stores_a_new_price_and_deletes_a_removed_one(
    manager_page: Page, method_and_url: tuple[Model, str]
) -> None:
    method, url = method_and_url
    manager_page.goto(url)
    pill = manager_page.locator(".lfs-action-bar")

    manager_page.get_by_role("button", name="Add Price").click()
    rows(manager_page).nth(1).get_by_label("Price").fill("3.50")
    rows(manager_page).nth(0).get_by_role("button", name="Delete").click()
    expect(rows(manager_page).nth(0).get_by_text("Will be deleted")).to_be_visible()
    assert stored(method) == [(2.0, 10)]

    pill.get_by_role("button", name="Save", exact=True).click()

    expect(manager_page.get_by_text("Prices have been saved.")).to_be_visible()
    assert stored(method) == [(3.5, 10)]
    expect(rows(manager_page)).to_have_count(1)
    expect(rows(manager_page).nth(0).get_by_label("Price")).to_have_value("3.50")


def test_saving_the_criteria_of_a_price_keeps_the_unsaved_changes_to_the_prices(
    manager_page: Page, method_and_url: tuple[Model, str]
) -> None:
    """Catches a criteria save that loads the tab again, which dropped a changed price and an added row the manager
    had not saved yet."""
    method, url = method_and_url
    price = method.prices.get()
    manager_page.goto(url)
    pill = manager_page.locator(".lfs-action-bar")
    rows(manager_page).nth(0).get_by_label("Price").fill("2.75")
    manager_page.get_by_role("button", name="Add Price").click()
    rows(manager_page).nth(1).get_by_label("Price").fill("3.50")

    rows(manager_page).nth(0).get_by_role("button", name="Edit Criteria").click()
    dialog = manager_page.get_by_role("dialog")
    dialog.get_by_role("button", name="Add criterion").click()
    dialog.locator("tbody.criteria tr.criterion input[name^='value-']").fill("50")
    dialog.get_by_role("button", name="Save criteria").click()

    expect(dialog).to_be_hidden()
    expect(manager_page.get_by_text("Criteria have been saved.")).to_be_visible()
    [criterion] = price.get_criteria()
    expect(rows(manager_page).nth(0)).to_contain_text(str(criterion))
    expect(rows(manager_page).nth(0).get_by_label("Price")).to_have_value("2.75")
    expect(rows(manager_page).nth(1).get_by_label("Price")).to_have_value("3.50")
    expect(pill).to_be_visible()
    assert stored(method) == [(2.0, 10)]

    pill.get_by_role("button", name="Save", exact=True).click()

    expect(manager_page.get_by_text("Prices have been saved.")).to_be_visible()
    assert stored(method) == [(2.75, 10), (3.5, 20)]
    assert [c.value for c in method.prices.get(priority=10).get_criteria()] == [50.0]


def test_a_price_marked_for_removal_cannot_open_its_criteria(
    manager_page: Page, method_and_url: tuple[Model, str]
) -> None:
    """Catches criteria being edited for a price that the next save deletes."""
    _, url = method_and_url
    manager_page.goto(url)
    row = rows(manager_page).nth(0)

    row.get_by_role("button", name="Delete").click()
    expect(row.get_by_role("button", name="Edit Criteria")).to_be_disabled()
    row.get_by_role("button", name="Undo").click()
    expect(row.get_by_role("button", name="Edit Criteria")).to_be_enabled()


def test_the_trash_button_of_a_price_is_muted_until_the_price_is_marked(
    manager_page: Page, method_and_url: tuple[Model, str]
) -> None:
    """Catches a red trash button at rest, which draws the eye from the prices, and a marked price whose button does
    not stand out. The lists outside sortable-items.js share the style of the image lists."""
    _, url = method_and_url
    manager_page.goto(url)
    row = rows(manager_page).nth(0)
    muted = re.compile(r"\bbtn-outline-secondary\b")
    marked = re.compile(r"\bbtn-danger\b")

    expect(row.get_by_role("button", name="Delete")).to_have_class(muted)
    row.get_by_role("button", name="Delete").click()
    expect(row.get_by_role("button", name="Undo")).to_have_class(marked)
    row.get_by_role("button", name="Undo").click()
    expect(row.get_by_role("button", name="Delete")).to_have_class(muted)
