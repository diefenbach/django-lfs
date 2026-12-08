"""The Products tab of a discount: products are dragged from the products on the left into the products of the
discount on the right and back, as on the Products tab of a category (test_manage_category_products.py), and saved
with the save pill. A discount without products applies to the whole cart: the tab says so while the list is or will
be empty."""

from playwright.sync_api import Locator, Page, expect

from lfs.discounts.models import Discount
from lfs.discounts.settings import DISCOUNT_TYPE_ABSOLUTE
from tests_e2e.test_manage_product_lists import drag, drop_at, product, row, save

WHOLE_CART = "Without products the discount applies to the whole cart."


def summer() -> Discount:
    return Discount.objects.create(name="Summer", value=10.0, type=DISCOUNT_TYPE_ABSOLUTE, active=True)


def tab(discount: Discount) -> str:
    return f"/manage/discount/{discount.id}/products/"


def products(page: Page) -> Locator:
    return page.locator("#products-table")


def picks(page: Page) -> Locator:
    return page.locator("#sortable-table")


def stored(discount: Discount) -> list[str]:
    return sorted(discount.products.values_list("name", flat=True))


def test_a_product_dragged_in_limits_the_discount_to_it(manager_page: Page, shop) -> None:
    discount = summer()
    product("Lamp")
    product("Apple")
    manager_page.goto(tab(discount))
    hint = manager_page.get_by_text(WHOLE_CART)
    expect(hint).to_be_visible()

    card = manager_page.locator("#picked-products").bounding_box()
    assert card is not None
    drop_at(
        manager_page,
        row(products(manager_page), "Apple"),
        card["x"] + card["width"] / 2,
        card["y"] + card["height"] / 2,
    )

    expect(row(picks(manager_page), "Apple").get_by_text("New")).to_be_visible()
    expect(hint).to_be_hidden()
    save(manager_page)
    assert stored(discount) == ["Apple"]
    expect(manager_page.get_by_text(WHOLE_CART)).to_be_hidden()


def test_taking_out_the_last_product_says_the_discount_will_apply_to_the_whole_cart(manager_page: Page, shop) -> None:
    discount = summer()
    discount.products.add(product("Lamp"))
    product("Apple")
    manager_page.goto(tab(discount))
    hint = manager_page.get_by_text(WHOLE_CART)
    expect(hint).to_be_hidden()

    drag(manager_page, row(picks(manager_page), "Lamp"), row(products(manager_page), "Apple"))
    expect(hint).to_be_visible()

    with manager_page.expect_navigation():
        manager_page.get_by_role("link", name="Cancel").click()
    assert stored(discount) == ["Lamp"]
    expect(manager_page.get_by_text(WHOLE_CART)).to_be_hidden()

    drag(manager_page, row(picks(manager_page), "Lamp"), row(products(manager_page), "Apple"))
    save(manager_page)
    assert stored(discount) == []
    expect(manager_page.get_by_text(WHOLE_CART)).to_be_visible()
