"""A visitor clicks the VAT note below a price in a product list and gets the shop's page with the shipping costs in a
new tab, not the product: on a category page the product card's title link covers the whole card."""

import re

import pytest
from playwright.sync_api import Page, expect

from lfs.catalog.models import Category, Product
from lfs.core.models import Shop
from lfs.page.models import Page as ShopPage
from lfs.tax.models import Tax

LISTS = {"category page": "/category-tools/", "search results": "/search/?q=spade"}


@pytest.fixture(autouse=True)
def spade(shop: Shop, tax: Tax) -> Product:
    """A spade in the category "Tools"; the shop's shipping costs page is "Delivery"."""
    shop.shipping_costs_page = ShopPage.objects.create(title="Delivery", slug="delivery", active=True, body="Costs")
    shop.save()
    product = Product.objects.create(name="Spade", slug="spade", price=10, tax=tax, active=True)
    Category.objects.create(name="Tools", slug="tools").products.add(product)
    return product


@pytest.mark.parametrize("path", LISTS.values(), ids=LISTS.keys())
def test_clicking_the_vat_note_opens_the_shipping_costs_page(visitor_page: Page, path: str) -> None:
    visitor_page.goto(path)

    with visitor_page.context.expect_page() as new_tab:
        visitor_page.locator(".price-disclaimer a").first.click()

    expect(new_tab.value).to_have_url(re.compile(r"/page/delivery/$"))
    expect(visitor_page).to_have_url(re.compile(re.escape(path) + "$"))
