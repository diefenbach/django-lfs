"""The price slider of the filter portlet reads the amounts in the price fields in the shop's language: "2.50" in an
English shop and "2,50" in a German one are the same price."""

import pytest
from playwright.sync_api import Page, expect
from portlets.models import PortletAssignment, Slot

from lfs.catalog.models import Category, Product
from lfs.portlet.models import FilterPortlet
from lfs.tax.models import Tax


@pytest.fixture
def fences(shop, tax: Tax) -> Category:
    """A category with products from 2.50 to 49.90 and the filter portlet on its right."""
    category = Category.objects.create(name="Fences", slug="fences")
    for slug, price in (("cheap", "2.50"), ("middle", "12"), ("dear", "49.90")):
        category.products.add(Product.objects.create(name=slug, slug=slug, active=True, price=price, tax=tax))
    PortletAssignment.objects.create(
        slot=Slot.objects.get_or_create(name="Right")[0], content=category, portlet=FilterPortlet.objects.create()
    )
    return category


@pytest.mark.parametrize("language", ["en", "de"])
def test_moving_both_handles_to_the_ends_resets_the_price_filter(
    visitor_page: Page, fences: Category, settings, language: str
) -> None:
    """The whole range is no filter: releasing the handles at the category's bounds removes a set price filter."""
    settings.LANGUAGE_CODE = language
    page = visitor_page
    page.goto("/category-fences/")
    reset = page.locator(".price-filter .filter-title a")
    low = page.locator(".price-slider-min")
    high = page.locator(".price-slider-max")
    expect(reset).to_have_count(0)

    low.focus()
    page.keyboard.press("ArrowRight")
    expect(reset).to_have_count(1)
    expect(page.locator('input[name="min"]')).to_have_value("3,00" if language == "de" else "3.00")
    expect(low).to_have_value("3")
    # The portlet is swapped in anew; the next key goes to the new slider once htmx has settled it.
    expect(page.locator(".htmx-request, .htmx-swapping, .htmx-settling")).to_have_count(0)

    low.focus()
    page.keyboard.press("Home")

    expect(reset).to_have_count(0)
    expect(page.locator('input[name="min"]')).to_have_value("2,50" if language == "de" else "2.50")
    expect(high).to_have_value("50")


@pytest.mark.parametrize(("language", "typed"), [("en", "12.50"), ("de", "12,50")])
def test_a_typed_price_moves_the_handle_to_it(visitor_page: Page, fences: Category, settings, language, typed) -> None:
    settings.LANGUAGE_CODE = language
    page = visitor_page
    page.goto("/category-fences/")
    # Hold the filter request, so the handle shows what the script made of the amount, not the server's answer.
    held = []
    page.route("**/set-price-filter/**", lambda route: held.append(route))

    page.locator('input[name="min"]').fill(typed)
    page.keyboard.press("Tab")

    expect(page.locator(".price-slider-min")).to_have_value("12")
    assert len(held) == 1
    held[0].continue_()
