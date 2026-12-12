"""The management on a phone: the pages with a list on the left (delivery times, products, ...) fit into a window 390
pixels wide without scrolling sideways, with the list above the content instead of squeezed beside it; on a wide
window the list stays beside the content."""

from collections.abc import Callable

import pytest
from django.urls import reverse
from playwright.sync_api import Page

from lfs.catalog.models import Category, DeliveryTime, Product, Property, PropertyGroup
from lfs.core.models import Shop
from lfs.customer_tax.models import CustomerTax
from lfs.discounts.models import Discount
from lfs.manufacturer.models import Manufacturer
from lfs.page.models import Page as ShopPage
from lfs.payment.models import PaymentMethod
from lfs.shipping.models import ShippingMethod
from lfs.tax.models import Tax
from lfs.voucher.models import VoucherGroup

PHONE = {"width": 390, "height": 844}

# Pages with a list on the left: a function that creates the object the page shows and returns its URL.
PAGES_WITH_LIST: dict[str, Callable[[], str]] = {
    "delivery time": lambda: reverse(
        "lfs_manage_delivery_time", args=[DeliveryTime.objects.create(min=1, max=3, unit=2).id]
    ),
    "payment method": lambda: reverse(
        "lfs_manage_payment_method", args=[PaymentMethod.objects.create(name="Invoice").id]
    ),
    "shipping method": lambda: reverse(
        "lfs_manage_shipping_method", args=[ShippingMethod.objects.create(name="Standard").id]
    ),
    "manufacturer": lambda: reverse(
        "lfs_manage_manufacturer", args=[Manufacturer.objects.create(name="Acme", slug="acme").id]
    ),
    "customer tax": lambda: reverse("lfs_manage_customer_tax", args=[CustomerTax.objects.create(rate=19).id]),
    "product tax": lambda: reverse("lfs_manage_tax", args=[Tax.objects.create(rate=7).id]),
    "voucher group": lambda: reverse("lfs_manage_voucher_group", args=[VoucherGroup.objects.create(name="Spring").id]),
    "discount": lambda: reverse("lfs_manage_discount", args=[Discount.objects.create(name="Summer sale", value=10).id]),
    "property": lambda: reverse("lfs_manage_property", args=[Property.objects.create(name="Colour").id]),
    "property group": lambda: reverse(
        "lfs_manage_property_group", args=[PropertyGroup.objects.create(name="Garden").id]
    ),
    "page": lambda: reverse("lfs_manage_page", args=[ShopPage.objects.create(title="Imprint", slug="imprint").id]),
    "category": lambda: reverse("lfs_manage_category", args=[Category.objects.create(name="Roses", slug="roses").id]),
    "product": lambda: reverse(
        "lfs_manage_product_data", args=[Product.objects.create(name="Rose Bush", slug="rose-bush", price=12.5).id]
    ),
}


def horizontal_overflow(page: Page) -> list[str]:
    """The page itself and every main, aside or scrolling box that is wider than its window, with the pixels it
    reaches beyond it."""
    return page.evaluate(
        """() => {
            const out = [];
            const root = document.documentElement;
            if (root.scrollWidth > root.clientWidth) out.push(`page: ${root.scrollWidth - root.clientWidth}`);
            for (const el of document.querySelectorAll('main, aside, .scrollable-content, .tab-content')) {
                if (el.scrollWidth > el.clientWidth + 1) {
                    out.push(`${el.tagName.toLowerCase()}.${el.className}: ${el.scrollWidth - el.clientWidth}`);
                }
            }
            return out;
        }"""
    )


@pytest.mark.parametrize("name", PAGES_WITH_LIST)
def test_page_with_a_list_fits_into_a_phone_with_the_list_above_the_content(
    manager_page: Page, shop: Shop, name: str, django_db_reset_sequences: None
) -> None:
    """The pages management needs the root page, which has the id 1 in every shop (``lfs_init``); the sequences start
    anew, so that the page created here is it also after other tests created pages."""
    url = PAGES_WITH_LIST[name]()
    manager_page.set_viewport_size(PHONE)
    manager_page.goto(url)

    assert horizontal_overflow(manager_page) == []
    aside = manager_page.locator(".row > aside").first.bounding_box()
    main = manager_page.locator(".row > main").first.bounding_box()
    assert aside["y"] + aside["height"] <= main["y"]
    assert main["width"] >= PHONE["width"] - 40


def test_list_stays_beside_the_content_on_a_wide_window(manager_page: Page, shop: Shop) -> None:
    url = PAGES_WITH_LIST["delivery time"]()
    manager_page.set_viewport_size({"width": 1280, "height": 800})
    manager_page.goto(url)

    aside = manager_page.locator(".row > aside").first.bounding_box()
    main = manager_page.locator(".row > main").first.bounding_box()
    assert aside["x"] + aside["width"] <= main["x"]
    assert aside["y"] == main["y"]
