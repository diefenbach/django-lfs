"""The product list beside the product pages loads its products page by page while the manager scrolls, and the
variants of a product when the manager opens them."""

import re

import pytest
from playwright.sync_api import Locator, Page, expect

from lfs.catalog.models import Product
from lfs.catalog.settings import PRODUCT_WITH_VARIANTS, VARIANT


@pytest.fixture
def products(shop) -> list[Product]:
    """120 active products, named so that the sidebar lists them in the order they were created."""
    return [Product.objects.create(name=f"Product {n:03}", slug=f"product-{n:03}", active=True) for n in range(120)]


def sidebar_links(page: Page) -> Locator:
    """The links of the products and variants in the sidebar."""
    return page.locator("#products-list a")


def scroll_sidebar_to_end(page: Page) -> None:
    """Scroll the sidebar down to the end of what it lists so far."""
    page.locator("#products-list > :last-child").scroll_into_view_if_needed()


def test_scrolling_down_loads_the_next_products(manager_page: Page, products: list[Product]) -> None:
    manager_page.goto(f"/manage/product/{products[0].id}/data/")
    expect(sidebar_links(manager_page)).to_have_count(50)

    scroll_sidebar_to_end(manager_page)
    expect(sidebar_links(manager_page)).to_have_count(100)
    # The loaded products leave the sidebar where it is instead of scrolling back to the open product.
    expect(manager_page.locator("#active-product")).not_to_be_in_viewport()
    scroll_sidebar_to_end(manager_page)

    expect(sidebar_links(manager_page)).to_have_count(120)
    expect(sidebar_links(manager_page).last).to_have_text("Product 119")


def test_the_open_product_is_listed_highlighted_and_in_view(manager_page: Page, products: list[Product]) -> None:
    manager_page.goto(f"/manage/product/{products[75].id}/data/")

    active = manager_page.locator("#active-product")
    expect(active).to_have_text("Product 075")
    expect(active).to_have_class(re.compile(r"\bbg-primary\b"))
    expect(active).to_be_in_viewport()
    expect(sidebar_links(manager_page)).to_have_count(100)

    sidebar_links(manager_page).get_by_text("Product 076").click()
    expect(manager_page.locator("#active-product")).to_have_text("Product 076")


def test_the_open_variant_is_listed_under_its_product(manager_page: Page, shop) -> None:
    shirt = Product.objects.create(name="Shirt", slug="shirt", sub_type=PRODUCT_WITH_VARIANTS, active=True)
    small = Product.objects.create(name="Shirt S", slug="shirt-s", sub_type=VARIANT, parent=shirt, active_name=True)

    manager_page.goto(f"/manage/product/{small.id}/data/")

    expect(manager_page.locator(f"#variants-{shirt.id}")).to_be_visible()
    expect(manager_page.locator("#active-product")).to_have_text("Shirt S")


def test_the_open_variant_is_written_in_white_on_its_highlight(manager_page: Page, shop) -> None:
    """The muted grey of the other variants is unreadable on the dark highlight of the open one."""
    shirt = Product.objects.create(name="Shirt", slug="shirt", sub_type=PRODUCT_WITH_VARIANTS, active=True)
    small = Product.objects.create(name="Shirt S", slug="shirt-s", sub_type=VARIANT, parent=shirt, active_name=True)

    manager_page.goto(f"/manage/product/{small.id}/data/")

    expect(manager_page.locator("#active-product")).to_have_css("color", "rgb(255, 255, 255)")


def test_searching_pages_through_the_matching_products(manager_page: Page, products: list[Product]) -> None:
    Product.objects.create(name="Other", slug="other", active=True)
    manager_page.goto(f"/manage/product/{products[0].id}/data/")

    manager_page.get_by_role("searchbox", name="Search products").fill("Product 0")
    # The unfiltered list has 50 links too; the count tells that the matching products are in. Scrolling before they
    # are scrolls the old list, and the new one comes back at the open product.
    expect(manager_page.locator("#product-count")).to_have_text(re.compile(r"\b100\s*$"))
    expect(sidebar_links(manager_page)).to_have_count(50)
    scroll_sidebar_to_end(manager_page)

    expect(sidebar_links(manager_page)).to_have_count(100)
    expect(manager_page.locator("#products-list")).not_to_contain_text("Product 100")
    expect(manager_page.locator("#products-list")).not_to_contain_text("Other")


def test_opening_a_product_loads_its_variants(manager_page: Page, shop) -> None:
    shirt = Product.objects.create(name="Shirt", slug="shirt", sub_type=PRODUCT_WITH_VARIANTS, active=True)
    for size in ("S", "M"):
        Product.objects.create(
            name=f"Shirt {size}", slug=f"shirt-{size}", sub_type=VARIANT, parent=shirt, active_name=True
        )
    other = Product.objects.create(name="Apron", slug="apron", active=True)
    manager_page.goto(f"/manage/product/{other.id}/data/")
    # The page brings the products only; the variants of the shirt come when the manager opens them.
    expect(sidebar_links(manager_page)).to_have_text(["Apron", "Shirt"])

    manager_page.get_by_role("button", name="Variants").click()

    expect(manager_page.locator(f"#variants-{shirt.id}").get_by_role("link")).to_have_text(["Shirt M", "Shirt S"])


def test_filtering_pages_through_the_matching_products(manager_page: Page, products: list[Product]) -> None:
    Product.objects.filter(pk__in=[p.id for p in products[60:70]]).update(active=False)
    manager_page.goto(f"/manage/product/{products[0].id}/data/")

    manager_page.locator("aside select[name=status]").select_option("active")
    with manager_page.expect_navigation():
        manager_page.get_by_role("button", name="Apply").click()
    expect(sidebar_links(manager_page)).to_have_count(50)
    scroll_sidebar_to_end(manager_page)
    expect(sidebar_links(manager_page)).to_have_count(100)
    scroll_sidebar_to_end(manager_page)

    expect(sidebar_links(manager_page)).to_have_count(110)
    expect(manager_page.locator("#products-list")).not_to_contain_text("Product 065")


def test_the_count_beside_the_search_follows_the_search(manager_page: Page, products: list[Product]) -> None:
    """The count comes with the list htmx swaps in while the manager types, not only with a page load."""
    manager_page.goto(f"/manage/product/{products[0].id}/data/")
    count = manager_page.locator("#product-count")
    expect(count).to_have_text(re.compile(r"\b120\s*$"))

    manager_page.get_by_role("searchbox", name="Search products").fill("Product 00")
    expect(sidebar_links(manager_page)).to_have_count(10)
    expect(count).to_have_text(re.compile(r"\b10\s*$"))

    manager_page.get_by_role("searchbox", name="Search products").fill("nothing like this")
    expect(count).to_have_text(re.compile(r"\b0\s*$"))


# Counts the listeners for "change" that scripts add to the document.
COUNT_CHANGE_LISTENERS = """
window.changeListeners = 0;
const addEventListener = EventTarget.prototype.addEventListener;
EventTarget.prototype.addEventListener = function (type, ...args) {
    if (this === document && type === 'change') window.changeListeners += 1;
    return addEventListener.call(this, type, ...args);
};
"""


def test_loading_products_into_the_sidebar_adds_no_listeners_to_the_variants_tab(
    manager_page: Page, products: list[Product]
) -> None:
    """The "select all" checkboxes of the variants tab listen once, not again for each product the sidebar loads."""
    apron = Product.objects.create(name="Apron", slug="apron", sub_type=PRODUCT_WITH_VARIANTS, active=True)
    for size in ("S", "M"):
        Product.objects.create(name=f"Apron {size}", slug=f"apron-{size}", sub_type=VARIANT, parent=apron)
    manager_page.add_init_script(COUNT_CHANGE_LISTENERS)
    manager_page.goto(f"/manage/product/{apron.id}/variants/")
    expect(sidebar_links(manager_page)).to_have_count(50)
    listeners = manager_page.evaluate("window.changeListeners")

    scroll_sidebar_to_end(manager_page)
    expect(sidebar_links(manager_page)).to_have_count(100)

    assert manager_page.evaluate("window.changeListeners") == listeners
    # The checkboxes still work: "select all" of the column Active activates both variants.
    manager_page.locator(".select-all-active").check()
    expect(manager_page.locator(".select-active:checked")).to_have_count(2)
