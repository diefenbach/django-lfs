"""Links inside a product card stay clickable although the card's name stretches its link over the whole card."""

import re

import pytest
from playwright.sync_api import Page, expect

from lfs.catalog.models import Category, Product
from lfs.page.models import Page as ShopPage


@pytest.fixture
def roses(rose_bush: Product) -> Category:
    """A category with the rose bush, and the shop's page about shipping costs, which the VAT note links to."""
    category = Category.objects.create(name="Roses", slug="roses")
    category.products.add(rose_bush)
    ShopPage.objects.create(title="Shipping costs", slug="versandkosten", active=True)
    return category


def test_the_vat_note_of_a_card_opens_the_shipping_costs_not_the_product(visitor_page: Page, roses) -> None:
    visitor_page.goto("/category-roses/")
    note = visitor_page.locator(".product .price-disclaimer a")

    with visitor_page.expect_popup() as popup:
        note.click()

    expect(popup.value).to_have_url(re.compile(r"/page/versandkosten/?$"))
    expect(visitor_page).to_have_url(re.compile(r"/category-roses/$"))
