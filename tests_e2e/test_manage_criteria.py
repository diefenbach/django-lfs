"""A shop manager orders criteria by dragging their rows (or with Alt+Arrow keys on the handle), on the criteria tab
of a discount and in the criteria modal of a shipping price; the order is stored with Save, Cancel brings back the
stored one, and the trash button marks a stored criterion for removal until saved. Values with several choices are
ticked as checkboxes, with a search field above a long list."""

import pytest
from playwright.sync_api import Locator, Page, expect

from lfs.core.models import Country, Shop
from lfs.criteria.models import CartPriceCriterion, CountryCriterion, Criterion, WeightCriterion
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


@pytest.fixture
def germany_only(summer: Discount) -> Discount:
    """The discount ``summer`` with a third criterion: the shipping country is Germany. The shop ships to the seven
    countries of its fixture."""
    criterion = CountryCriterion.objects.create(content=summer, operator=Criterion.IS_SELECTED, position=30)
    criterion.value.add(Country.objects.get(code="de"))
    return summer


def country_row(page: Page) -> Locator:
    return page.locator("tbody.criteria tr.criterion").filter(has=page.locator("[data-criterion-checkboxes]"))


def stored_codes(discount: Discount) -> set[str]:
    """The codes of the countries of the discount's country criterion."""
    criterion = Discount.objects.get(pk=discount.pk).get_criteria()[2]
    return {country.code for country in criterion.value.all()}


def ship_also_to(shop: Shop, *names: str) -> None:
    """Let the shop also ship to new countries of these names."""
    for name in names:
        shop.shipping_countries.add(Country.objects.create(code=name[:2].lower(), name=name))


def test_checked_values_are_stored_with_save(manager_page: Page, germany_only: Discount) -> None:
    manager_page.goto(f"/manage/discount/{germany_only.id}/criteria")
    row = country_row(manager_page)
    row.get_by_label("Deutschland", exact=True).uncheck()
    row.get_by_label("Österreich", exact=True).check()
    row.get_by_label("France", exact=True).check()
    manager_page.locator(".lfs-action-bar").get_by_role("button", name="Save", exact=True).click()
    expect(manager_page.get_by_text("Criteria have been saved.")).to_be_visible()

    manager_page.reload()
    row = country_row(manager_page)
    expect(row.get_by_label("Österreich", exact=True)).to_be_checked()
    expect(row.get_by_label("France", exact=True)).to_be_checked()
    expect(row.get_by_label("Deutschland", exact=True)).not_to_be_checked()
    assert stored_codes(germany_only) == {"at", "fr"}


def test_the_search_field_shows_only_above_more_than_eight_values(
    manager_page: Page, shop: Shop, germany_only: Discount
) -> None:
    ship_also_to(shop, "Testland")
    manager_page.goto(f"/manage/discount/{germany_only.id}/criteria")
    expect(country_row(manager_page).get_by_role("checkbox")).to_have_count(8)
    expect(country_row(manager_page).get_by_role("searchbox")).to_have_count(0)

    ship_also_to(shop, "Utopia")
    manager_page.reload()
    expect(country_row(manager_page).get_by_role("checkbox")).to_have_count(9)
    expect(country_row(manager_page).get_by_role("searchbox", name="Search")).to_be_visible()


def test_the_search_field_filters_case_insensitively_and_enter_does_not_save(
    manager_page: Page, shop: Shop, germany_only: Discount
) -> None:
    ship_also_to(shop, "Testland", "Utopia")
    manager_page.goto(f"/manage/discount/{germany_only.id}/criteria")
    row = country_row(manager_page)
    row.get_by_label("Österreich", exact=True).check()
    search = row.get_by_role("searchbox", name="Search")

    search.fill("DEUTSCH")
    expect(row.get_by_label("Deutschland", exact=True)).to_be_visible()
    expect(row.get_by_label("Österreich", exact=True)).to_be_hidden()
    expect(row.get_by_label("Utopia", exact=True)).to_be_hidden()
    search.press("Enter")
    manager_page.wait_for_timeout(500)
    expect(manager_page.get_by_text("Criteria have been saved.")).to_have_count(0)
    assert stored_codes(germany_only) == {"de"}

    search.fill("")
    expect(row.get_by_label("Österreich", exact=True)).to_be_visible()
    expect(row.get_by_label("Österreich", exact=True)).to_be_checked()
