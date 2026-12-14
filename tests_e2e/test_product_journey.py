"""A shop manager creates a product in the management interface, and a visitor then finds it in the shop."""

from decimal import Decimal

import re

from django.contrib.contenttypes.models import ContentType
from playwright.sync_api import Page, expect
from reviews.models import Review

from lfs.catalog.models import Category, Product
from lfs.tax.models import Tax


def test_product_created_by_manager_is_shown_to_visitors(manager_page: Page, visitor_page: Page, tax: Tax) -> None:
    garden = Category.objects.create(name="Garden", slug="garden")

    manager_page.goto("/manage/products/")
    manager_page.get_by_role("button", name="Create Your First Product").click()
    dialog = manager_page.get_by_role("dialog")
    dialog.get_by_label("Name").fill("Rose Bush")
    dialog.get_by_label("Slug").fill("rose-bush")
    dialog.get_by_role("button", name="Add Product").click()

    manager_page.wait_for_url("**/data/")
    manager_page.get_by_label("Active", exact=True).check()
    manager_page.get_by_label("Price", exact=True).fill("12.50")
    manager_page.get_by_label("Tax", exact=True).select_option(label="19%")
    manager_page.get_by_role("button", name="Save", exact=True).click()
    expect(manager_page.get_by_text("Product data has been saved.")).to_be_visible()

    manager_page.get_by_role("tab", name="Categories").click()
    manager_page.get_by_label("Garden").check()
    manager_page.get_by_role("button", name="Save", exact=True).click()
    expect(manager_page.get_by_text("Categories have been saved.")).to_be_visible()

    product = Product.objects.get(slug="rose-bush")
    assert product.active
    assert product.price == Decimal("12.50")
    assert product.tax == tax
    assert list(product.categories.all()) == [garden]

    visitor_page.goto("/category-garden/")
    visitor_page.get_by_role("link", name="Rose Bush").first.click()

    expect(visitor_page).to_have_url(re.compile(r"/product/rose-bush/$"))
    expect(visitor_page.get_by_role("heading", name="Rose Bush")).to_be_visible()
    expect(visitor_page.get_by_text("12.50 EUR").first).to_be_visible()


def test_inactive_product_is_not_shown_to_visitors(manager_page: Page, visitor_page: Page, tax: Tax) -> None:
    garden = Category.objects.create(name="Garden", slug="garden")
    product = Product.objects.create(name="Rose Bush", slug="rose-bush", price=12.5, tax=tax, active=True)
    product.categories.add(garden)

    manager_page.goto(f"/manage/product/{product.id}/data/")
    manager_page.get_by_label("Active", exact=True).uncheck()
    manager_page.get_by_role("button", name="Save", exact=True).click()
    expect(manager_page.get_by_text("Product data has been saved.")).to_be_visible()

    visitor_page.goto("/category-garden/")
    expect(visitor_page.get_by_role("link", name="Rose Bush")).to_have_count(0)
    response = visitor_page.goto("/product/rose-bush/")
    assert response is not None and response.status == 404


# Counts the calls of scrollIntoView, which the click on the stars makes to bring the reviews tab into view.
COUNT_SCROLLS = """
window.scrolls = 0;
const scrollIntoView = Element.prototype.scrollIntoView;
Element.prototype.scrollIntoView = function (...args) {
    window.scrolls += 1;
    return scrollIntoView.apply(this, args);
};
"""


def test_the_stars_show_the_reviews_tab_once(visitor_page: Page, rose_bush: Product) -> None:
    """One click on the stars shows the reviews tab and scrolls to it once, not once for each of two handlers."""
    Review.objects.create(
        content_type=ContentType.objects.get_for_model(Product), content_id=rose_bush.id, score=4, active=True
    )
    visitor_page.add_init_script(COUNT_SCROLLS)
    visitor_page.goto("/product/rose-bush/")
    scrolls = visitor_page.evaluate("window.scrolls")

    visitor_page.locator(".product-box a.average-rating").click()

    expect(visitor_page.get_by_role("tab", name="Reviews")).to_have_attribute("aria-selected", "true")
    expect(visitor_page.locator("#reviews")).to_be_visible()
    assert visitor_page.evaluate("window.scrolls") == scrolls + 1
