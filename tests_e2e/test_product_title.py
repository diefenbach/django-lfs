"""The product title stands above the columns with the shop's common top spacing, so image and buy box start level with
the first portlet beside them. Where they stand depends on the theme's CSS, which the server-side tests in
src/lfs/theme/tests cannot see."""

import pytest
from playwright.sync_api import Page
from portlets.models import PortletAssignment, Slot

from lfs.catalog.models import Category, Product
from lfs.core.models import Shop
from lfs.portlet.models import TextPortlet

DESKTOP = {"width": 1440, "height": 900}


@pytest.fixture
def rose_page(visitor_page: Page, shop: Shop, rose_bush: Product) -> Page:
    """The rose bush's page on a desktop, with a text portlet in the shop's right slot, which the product inherits through
    its category."""
    Category.objects.create(name="Roses", slug="roses").products.add(rose_bush)
    PortletAssignment.objects.create(
        slot=Slot.objects.get_or_create(name="Right")[0],
        content=shop,
        portlet=TextPortlet.objects.create(title="Delivery", text="<p>Within a week.</p>"),
    )
    visitor_page.set_viewport_size(DESKTOP)
    visitor_page.goto("/product/rose-bush/")
    return visitor_page


def top(page: Page, selector: str) -> float:
    """The top of the first element matching ``selector``, in pixels from the top of the page."""
    return page.locator(selector).first.evaluate("e => e.getBoundingClientRect().top + window.scrollY")


def test_product_title_brings_no_top_margin_of_its_own(rose_page: Page) -> None:
    """A margin of its own (eh's mt-3) added to #content's spacing, so the product page started lower than the others."""
    title = rose_page.locator("h1.product-title")

    assert title.evaluate("e => getComputedStyle(e).marginTop") == "0px"
    breadcrumbs = rose_page.locator("#breadcrumbs").evaluate("e => e.getBoundingClientRect().bottom + window.scrollY")
    assert round(top(rose_page, "h1.product-title") - breadcrumbs) == 24


def test_product_image_starts_level_with_the_first_portlet(rose_page: Page) -> None:
    """With the title inside the content column, image and buy box started a heading's height below the portlet."""
    assert top(rose_page, ".pid .main-image") == top(rose_page, "aside .portlet")
