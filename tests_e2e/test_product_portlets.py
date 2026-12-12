"""The product rows of the theme's product portlets in a real browser: the price line stands left-aligned under the
name, sale price before the struck-through old price and the discount badge, and the base price on a line of its own.

The rows are laid out by the theme's CSS only, so the server-side tests in src/lfs/theme/tests cannot see where they
stand.
"""

from collections.abc import Iterator

import pytest
from django.urls import reverse
from playwright.sync_api import Browser, Locator, Page
from portlets.models import PortletAssignment, Slot

from lfs.catalog.models import Category, Product
from lfs.core.models import Shop
from lfs.portlet.models import ForsalePortlet
from tests_e2e.conftest import TIMEOUT_MS

DESKTOP = {"width": 1440, "height": 900}
PHONE = {"width": 390, "height": 844}


@pytest.fixture
def fences(shop: Shop) -> Category:
    """A category with a fence board on sale for 1.90 instead of 2.50, priced per piece with a base price per metre,
    and the for-sale portlet in the shop's left slot, which every category inherits."""
    category = Category.objects.create(name="Fences", slug="fences")
    board = Product.objects.create(
        name="Fence board larch 19x66, 0.80 m",
        slug="fence-board",
        active=True,
        price=2.5,
        for_sale=True,
        for_sale_price=1.9,
        price_unit="Stück",
        active_base_price=True,
        base_price_unit="m",
        base_price_amount=0.8,
    )
    category.products.add(board)
    PortletAssignment.objects.create(
        slot=Slot.objects.get_or_create(name="Left")[0], content=shop, portlet=ForsalePortlet.objects.create()
    )
    return category


@pytest.fixture
def open_fences(browser: Browser, live_server, fences: Category) -> Iterator:
    """Opens the Fences page at the given viewport."""
    contexts = []

    def open_(viewport: dict[str, int]) -> Page:
        context = browser.new_context(base_url=live_server.url, viewport=viewport)
        contexts.append(context)
        context.set_default_timeout(TIMEOUT_MS)
        page = context.new_page()
        page.goto(reverse("lfs_category", kwargs={"slug": "fences"}))
        return page

    yield open_
    for context in contexts:
        context.close()


def box(locator: Locator) -> dict[str, float]:
    """The bounding box of the element, which must be visible."""
    result = locator.bounding_box()
    assert result is not None
    return result


@pytest.mark.parametrize("viewport", [DESKTOP, PHONE], ids=["desktop", "phone"])
def test_price_line_stands_left_aligned_under_the_name_with_the_base_price_below(open_fences, viewport) -> None:
    """The prices stood right-aligned under a left-aligned name, so the eye had to jump from one edge to the other."""
    row = open_fences(viewport).locator(".forsale-products-portlet .portlet-product")
    name = box(row.locator(".portlet-product-name"))
    sale = box(row.locator(".for-sale-price"))
    old = box(row.locator(".for-sale-standard-price"))
    badge = box(row.locator(".portlet-product-discount"))
    base = box(row.locator(".portlet-product-base-price"))

    assert abs(sale["x"] - name["x"]) < 1
    assert sale["y"] >= name["y"] + name["height"] - 1
    assert sale["x"] + sale["width"] <= old["x"]
    assert base["y"] >= max(sale["y"] + sale["height"], badge["y"] + badge["height"]) - 1
    assert abs(base["x"] - name["x"]) < 1
