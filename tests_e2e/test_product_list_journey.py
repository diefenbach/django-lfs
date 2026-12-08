"""A visitor scrolls through a product list: the next pages load by themselves twice, then on a click; on a category
the address follows the page in view, so a reload or the way back from a product lands where the visitor was. The
search loads the same way but keeps its address."""

import re

import pytest
from playwright.sync_api import Page, expect

from lfs.catalog.models import Category, Product
from lfs.core.models import Shop
from lfs.tax.models import Tax

# Twelve products per page: three rows of four on the wide default window.
PER_PAGE = 12


@pytest.fixture
def fences(shop: Shop, tax: Tax) -> Category:
    """Sixty fences (five pages), the cheapest first; the shop and the category show three rows of four."""
    shop.product_rows, shop.product_cols = 3, 4
    shop.save()
    category = Category.objects.create(name="Fences", slug="fences")
    for i in range(60):
        product = Product.objects.create(name=f"Fence {i:02d}", slug=f"fence-{i}", price=i + 1, tax=tax, active=True)
        category.products.add(product)
    return category


def products(page: Page):
    return page.locator("[data-list-page]")


def first_of_page(page: Page, number: int):
    return page.locator(f'[data-list-page="{number}"]').first


def scroll_to_the_end(page: Page) -> None:
    page.mouse.wheel(0, 100000)
    page.wait_for_load_state("networkidle")


def test_the_list_loads_twice_by_itself_then_on_a_click(visitor_page: Page, fences) -> None:
    visitor_page.goto("/category-fences/")
    expect(products(visitor_page)).to_have_count(PER_PAGE)
    expect(visitor_page.get_by_text("You have seen 12 of 60 products")).to_be_visible()

    scroll_to_the_end(visitor_page)
    scroll_to_the_end(visitor_page)
    expect(products(visitor_page)).to_have_count(3 * PER_PAGE)

    scroll_to_the_end(visitor_page)
    expect(products(visitor_page)).to_have_count(3 * PER_PAGE)
    expect(visitor_page.get_by_text("You have seen 36 of 60 products")).to_be_visible()

    visitor_page.get_by_role("link", name="Load more products").click()
    expect(products(visitor_page)).to_have_count(4 * PER_PAGE)
    visitor_page.get_by_role("link", name="Load more products").click()
    expect(products(visitor_page)).to_have_count(5 * PER_PAGE)
    expect(visitor_page.get_by_role("link", name="Load more products")).to_have_count(0)


def test_the_address_follows_the_page_in_view(visitor_page: Page, fences) -> None:
    visitor_page.goto("/category-fences/")
    scroll_to_the_end(visitor_page)
    scroll_to_the_end(visitor_page)
    expect(products(visitor_page)).to_have_count(3 * PER_PAGE)

    first_of_page(visitor_page, 3).evaluate("cell => cell.scrollIntoView({block: 'center'})")
    expect(visitor_page).to_have_url(re.compile(r"/category-fences/\?start=3$"))

    visitor_page.evaluate("window.scrollTo(0, 0)")
    expect(visitor_page).to_have_url(re.compile(r"/category-fences/$"))


def test_an_address_with_a_page_scrolls_to_it(visitor_page: Page, fences) -> None:
    visitor_page.goto("/category-fences/?start=3")

    expect(products(visitor_page)).to_have_count(3 * PER_PAGE)
    expect(visitor_page.get_by_role("link", name="Fence 24")).to_be_in_viewport()
    expect(visitor_page.get_by_role("link", name="Fence 00")).not_to_be_in_viewport()


def test_back_from_a_product_lands_at_that_product(visitor_page: Page, fences) -> None:
    visitor_page.goto("/category-fences/")
    scroll_to_the_end(visitor_page)
    scroll_to_the_end(visitor_page)
    expect(products(visitor_page)).to_have_count(3 * PER_PAGE)

    visitor_page.get_by_role("link", name="Fence 30").click()
    expect(visitor_page.get_by_role("heading", level=1)).to_have_text("Fence 30")
    visitor_page.go_back()

    expect(visitor_page).to_have_url(re.compile(r"/category-fences/\?start=3$"))
    expect(visitor_page.get_by_role("link", name="Fence 30")).to_be_in_viewport()


def test_the_search_loads_the_same_way_and_keeps_its_address(visitor_page: Page, fences) -> None:
    visitor_page.goto("/search/?q=fence")
    expect(products(visitor_page)).to_have_count(PER_PAGE)

    scroll_to_the_end(visitor_page)
    scroll_to_the_end(visitor_page)
    expect(products(visitor_page)).to_have_count(3 * PER_PAGE)
    expect(visitor_page).to_have_url(re.compile(r"/search/\?q=fence$"))
