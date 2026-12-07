"""A shop manager orders criteria by dragging their rows (or with Alt+Arrow keys on the handle), on the criteria tab
of a discount and in the criteria modal of a shipping price; the order is stored with Save, Cancel brings back the
stored one, and the trash button marks a stored criterion for removal until saved."""

import pytest
from playwright.sync_api import Locator, Page, expect

from lfs.criteria.models import CartPriceCriterion, Criterion, WeightCriterion
from lfs.discounts.models import Discount
from lfs.shipping.models import ShippingMethod, ShippingMethodPrice

CART_PRICE = "lfs.criteria.models.CartPriceCriterion"
WEIGHT = "lfs.criteria.models.WeightCriterion"


def with_two_criteria(obj):
    """Give ``obj`` the criteria cart price > 10 and weight > 5, in this order."""
    CartPriceCriterion.objects.create(content=obj, operator=Criterion.GREATER_THAN, value=10, position=10)
    WeightCriterion.objects.create(content=obj, operator=Criterion.GREATER_THAN, value=5, position=20)
    return obj


@pytest.fixture
def summer(shop) -> Discount:
    """A discount with two criteria."""
    return with_two_criteria(Discount.objects.create(name="Summer sale", value=10.0))


def stored_types(obj) -> list[type]:
    obj = type(obj).objects.get(pk=obj.pk)
    return [type(criterion) for criterion in obj.get_criteria()]


def expect_types(rows: Locator, types: list[str]) -> None:
    """Expect the rows to show criteria of these types, in this order."""
    expect(rows).to_have_count(len(types))
    for index, type_ in enumerate(types):
        expect(rows.nth(index).locator("select.criterion-type")).to_have_value(type_)


def drag_above(page: Page, row: Locator, target: Locator) -> None:
    """Drag a row by its handle onto the upper edge of a target row and drop it there.

    The mouse moves in steps: SortableJS only moves rows when it sees the pointer pass over them.
    """
    start = row.locator("[data-criterion-handle]").bounding_box()
    end = target.bounding_box()
    assert start is not None and end is not None
    page.mouse.move(start["x"] + start["width"] / 2, start["y"] + start["height"] / 2)
    page.mouse.down()
    page.mouse.move(end["x"] + 20, end["y"] + 3, steps=20)
    page.wait_for_timeout(200)
    page.mouse.move(end["x"] + 21, end["y"] + 3, steps=2)
    page.mouse.up()


def test_a_dragged_order_is_stored_with_save(manager_page: Page, summer: Discount) -> None:
    manager_page.goto(f"/manage/discount/{summer.id}/criteria")
    rows = manager_page.locator("tbody.criteria tr.criterion")
    pill = manager_page.locator(".lfs-action-bar")
    expect_types(rows, [CART_PRICE, WEIGHT])
    expect(pill).to_be_hidden()

    drag_above(manager_page, rows.nth(1), rows.nth(0))
    expect_types(rows, [WEIGHT, CART_PRICE])
    pill.get_by_role("button", name="Save", exact=True).click()
    expect(manager_page.get_by_text("Criteria have been saved.")).to_be_visible()

    manager_page.reload()
    expect_types(rows, [WEIGHT, CART_PRICE])
    assert stored_types(summer) == [WeightCriterion, CartPriceCriterion]


def test_cancel_brings_back_the_stored_order(manager_page: Page, summer: Discount) -> None:
    manager_page.goto(f"/manage/discount/{summer.id}/criteria")
    rows = manager_page.locator("tbody.criteria tr.criterion")
    pill = manager_page.locator(".lfs-action-bar")

    drag_above(manager_page, rows.nth(1), rows.nth(0))
    expect_types(rows, [WEIGHT, CART_PRICE])
    pill.get_by_role("link", name="Cancel").click()

    expect_types(rows, [CART_PRICE, WEIGHT])
    expect(pill).to_be_hidden()
    assert stored_types(summer) == [CartPriceCriterion, WeightCriterion]


def test_alt_arrow_keys_on_the_handle_move_the_row(manager_page: Page, summer: Discount) -> None:
    manager_page.goto(f"/manage/discount/{summer.id}/criteria")
    rows = manager_page.locator("tbody.criteria tr.criterion")
    handle = rows.nth(1).locator("[data-criterion-handle]")

    handle.press("Alt+ArrowUp")
    expect_types(rows, [WEIGHT, CART_PRICE])
    expect(rows.nth(0).locator("[data-criterion-handle]")).to_be_focused()
    # Not past the first row.
    manager_page.keyboard.press("Alt+ArrowUp")
    expect_types(rows, [WEIGHT, CART_PRICE])

    manager_page.keyboard.press("Alt+ArrowDown")
    expect_types(rows, [CART_PRICE, WEIGHT])
    expect(manager_page.locator(".lfs-action-bar")).to_be_hidden()


def test_removal_is_marked_can_be_undone_and_is_stored_with_save(manager_page: Page, summer: Discount) -> None:
    manager_page.goto(f"/manage/discount/{summer.id}/criteria")
    rows = manager_page.locator("tbody.criteria tr.criterion")
    pill = manager_page.locator(".lfs-action-bar")
    weight = rows.nth(1)

    weight.get_by_role("button", name="Remove criterion").click()
    expect(weight.get_by_text("Will be removed")).to_be_visible()
    expect(weight.locator("select.criterion-type")).to_be_disabled()
    expect(pill).to_be_visible()
    weight.get_by_role("button", name="Undo").click()
    expect(weight.get_by_text("Will be removed")).to_be_hidden()
    expect(pill).to_be_hidden()

    weight.get_by_role("button", name="Remove criterion").click()
    pill.get_by_role("button", name="Save", exact=True).click()

    expect_types(rows, [CART_PRICE])
    assert stored_types(summer) == [CartPriceCriterion]


def test_the_order_of_a_shipping_prices_criteria_is_stored_from_its_modal(manager_page: Page, shop) -> None:
    method = ShippingMethod.objects.create(name="Standard", price=4.9)
    price = with_two_criteria(ShippingMethodPrice.objects.create(shipping_method=method, price=2.5))
    manager_page.goto(f"/manage/shipping-method/{method.id}/prices/")

    manager_page.get_by_role("button", name="Edit Criteria").click()
    dialog = manager_page.get_by_role("dialog")
    rows = dialog.locator("tbody.criteria tr.criterion")
    expect_types(rows, [CART_PRICE, WEIGHT])
    drag_above(manager_page, rows.nth(1), rows.nth(0))
    expect_types(rows, [WEIGHT, CART_PRICE])
    with manager_page.expect_navigation():
        dialog.get_by_role("button", name="Save", exact=True).click()

    assert stored_types(price) == [WeightCriterion, CartPriceCriterion]
    manager_page.get_by_role("button", name="Edit Criteria").click()
    expect_types(manager_page.get_by_role("dialog").locator("tbody.criteria tr.criterion"), [WEIGHT, CART_PRICE])


def test_cancel_in_a_shipping_prices_modal_keeps_the_stored_order(manager_page: Page, shop) -> None:
    method = ShippingMethod.objects.create(name="Standard", price=4.9)
    price = with_two_criteria(ShippingMethodPrice.objects.create(shipping_method=method, price=2.5))
    manager_page.goto(f"/manage/shipping-method/{method.id}/prices/")

    manager_page.get_by_role("button", name="Edit Criteria").click()
    dialog = manager_page.get_by_role("dialog")
    rows = dialog.locator("tbody.criteria tr.criterion")
    drag_above(manager_page, rows.nth(1), rows.nth(0))
    expect_types(rows, [WEIGHT, CART_PRICE])
    dialog.get_by_role("button", name="Cancel").click()
    expect(dialog).to_be_hidden()

    manager_page.get_by_role("button", name="Edit Criteria").click()
    expect_types(manager_page.get_by_role("dialog").locator("tbody.criteria tr.criterion"), [CART_PRICE, WEIGHT])
    assert stored_types(price) == [CartPriceCriterion, WeightCriterion]
