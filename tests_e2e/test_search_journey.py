"""A visitor searches the shop: suggestions while typing, the results page, and its sorting."""

import pytest
from playwright.sync_api import Page, expect

from lfs.catalog.models import Product
from lfs.tax.models import Tax


@pytest.fixture
def garden_products(tax: Tax) -> None:
    """Two active roses (12.50 and 5.00), a tulip, and an inactive rose."""
    for name, price, active in (
        ("Rose Bush", 12.5, True),
        ("Rose Fertilizer", 5, True),
        ("Tulip Bulbs", 3, True),
        ("Rose Classic", 9, False),
    ):
        Product.objects.create(name=name, slug=name.lower().replace(" ", "-"), price=price, tax=tax, active=active)


def result_names(page: Page) -> list[str]:
    """The names of the products on the results page, in their order; the default theme marks them as h3."""
    return page.get_by_role("main").get_by_role("heading", level=3).all_inner_texts()


def test_typing_shows_suggestions_that_lead_to_the_product(visitor_page: Page, garden_products) -> None:
    visitor_page.goto("/")
    # The live search reacts to key presses, so the text is typed, not filled in.
    visitor_page.get_by_role("searchbox", name="Search").press_sequentially("rose")

    suggestions = visitor_page.locator("#livesearch-result")
    expect(suggestions.get_by_role("link", name="All results (2)")).to_be_visible()
    expect(suggestions.get_by_role("link", name="Rose Bush")).to_be_visible()
    expect(suggestions.get_by_role("link", name="Rose Fertilizer")).to_be_visible()
    expect(suggestions.get_by_role("link", name="Rose Classic")).to_have_count(0)
    expect(suggestions.get_by_role("link", name="Tulip Bulbs")).to_have_count(0)

    suggestions.get_by_role("link", name="Rose Bush").click()

    expect(visitor_page.get_by_role("heading", level=1)).to_have_text("Rose Bush")


def test_the_results_page_lists_the_active_matches_and_keeps_the_chosen_sorting_until_relevance_again(
    visitor_page: Page, garden_products
) -> None:
    visitor_page.goto("/")
    search = visitor_page.get_by_role("searchbox", name="Search")
    search.fill("rose")
    search.press("Enter")

    # The search field keeps the term; the number of matches stands as a pill above the cards, as in a category.
    expect(visitor_page.locator("#search-page-input")).to_have_value("rose")
    expect(visitor_page.get_by_text("2 products", exact=True)).to_be_visible()
    # By relevance until the visitor chooses: both match by name and are deliverable, so the cheapest comes first
    assert result_names(visitor_page) == ["Rose Fertilizer", "Rose Bush"]

    # The sorting field has no label in the default theme; it is the only select field on the page.
    with visitor_page.expect_navigation():
        visitor_page.get_by_role("main").get_by_role("combobox").select_option(label="Price descending")
    expect(visitor_page.get_by_role("main").get_by_role("heading", level=3).first).to_have_text("Rose Bush")
    assert result_names(visitor_page) == ["Rose Bush", "Rose Fertilizer"]

    visitor_page.goto("/search/?q=rose")
    assert result_names(visitor_page) == ["Rose Bush", "Rose Fertilizer"]

    with visitor_page.expect_navigation():
        visitor_page.get_by_role("main").get_by_role("combobox").select_option(label="Relevance")
    assert result_names(visitor_page) == ["Rose Fertilizer", "Rose Bush"]
