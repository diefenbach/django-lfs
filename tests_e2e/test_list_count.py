"""The number of products of a category in the browser: beside the category's description, level with its last line
on the right (below the text on phones), beside the heading without a description; the filter keeps it up to date
(portlets.js)."""

import pytest
from playwright.sync_api import Page, expect
from portlets.models import PortletAssignment, Slot

from lfs.catalog.models import Category, Product
from lfs.portlet.models import FilterPortlet
from lfs.tax.models import Tax

# From xl the portlets stand beside the products.
DESKTOP = {"width": 1300, "height": 900}
PHONE = {"width": 390, "height": 844}
DESCRIPTION = "<p>Fences of every height and wood, for gardens large and small.</p><p>Ask us for advice.</p>"


@pytest.fixture
def fences(shop, tax: Tax) -> Category:
    """A category with five fences from 10 to 14 and the filter portlet on its right."""
    category = Category.objects.create(name="Fences", slug="fences")
    for number in range(5):
        category.products.add(
            Product.objects.create(
                name=f"Fence {number}", slug=f"fence-{number}", price=10 + number, tax=tax, active=True
            )
        )
    PortletAssignment.objects.create(
        slot=Slot.objects.get_or_create(name="Right")[0], content=category, portlet=FilterPortlet.objects.create()
    )
    return category


def test_filter_updates_the_number_beside_the_description(visitor_page: Page, fences: Category) -> None:
    """The number kept the count of the unfiltered list; then portlets.js only looked for it beside the heading."""
    Category.objects.filter(pk=fences.pk).update(description=DESCRIPTION)
    visitor_page.set_viewport_size(DESKTOP)
    visitor_page.goto("/category-fences/")
    count = visitor_page.locator(".list-intro .lfs-list-total")
    expect(count).to_have_text("5 products")

    visitor_page.locator("#portlet-filter input[name=max]").fill("12")
    visitor_page.locator("#portlet-filter input[name=max]").dispatch_event("change")

    expect(count).to_have_text("3 products")
    expect(visitor_page.locator(".cpd [data-product-id]")).to_have_count(3)

    visitor_page.locator("#portlet-filter input[name=min]").fill("100")
    visitor_page.locator("#portlet-filter input[name=max]").fill("200")
    visitor_page.locator("#portlet-filter input[name=max]").dispatch_event("change")

    expect(visitor_page.locator(".cpd [data-product-id]")).to_have_count(0)
    expect(count).to_be_hidden()


def test_number_stands_level_with_the_descriptions_last_line_on_the_right(visitor_page: Page, fences: Category) -> None:
    """On wide screens the number closes the description's last line at the right edge of the column."""
    Category.objects.filter(pk=fences.pk).update(description=DESCRIPTION)
    visitor_page.set_viewport_size(DESKTOP)
    visitor_page.goto("/category-fences/")

    count = visitor_page.locator(".list-intro .lfs-list-total").bounding_box()
    last_line = visitor_page.locator(".category-description p").last.bounding_box()
    intro = visitor_page.locator(".list-intro").bounding_box()
    assert count["y"] + count["height"] == pytest.approx(last_line["y"] + last_line["height"], abs=4)
    assert count["x"] + count["width"] == pytest.approx(intro["x"] + intro["width"], abs=0.5)


def test_number_goes_below_the_description_on_phones(visitor_page: Page, fences: Category) -> None:
    """A phone has no room beside the text; the number follows it on the left."""
    Category.objects.filter(pk=fences.pk).update(description=DESCRIPTION)
    visitor_page.set_viewport_size(PHONE)
    visitor_page.goto("/category-fences/")

    count = visitor_page.locator(".list-intro .lfs-list-total").bounding_box()
    description = visitor_page.locator(".category-description").bounding_box()
    assert count["y"] >= description["y"] + description["height"]
    assert count["x"] == pytest.approx(description["x"], abs=0.5)


def test_filter_updates_the_number_beside_the_heading_without_description(visitor_page: Page, fences: Category) -> None:
    """Without a description the number stays beside the heading, and the filter keeps it up to date there."""
    visitor_page.set_viewport_size(DESKTOP)
    visitor_page.goto("/category-fences/")
    count = visitor_page.locator(".list-heading .lfs-list-total")
    expect(count).to_have_text("5 products")

    visitor_page.locator("#portlet-filter input[name=max]").fill("12")
    visitor_page.locator("#portlet-filter input[name=max]").dispatch_event("change")

    expect(count).to_have_text("3 products")
