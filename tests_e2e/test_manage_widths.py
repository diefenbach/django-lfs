"""One width rule for the whole management, checked on a very wide screen (2560 px): single-column forms, rich text
editors, uploads and single search fields are at most 48rem wide (like the product's data form), the list on the left
has a fixed width instead of a quarter of the screen, image grids show more columns instead of bigger cards, and a
variant shows its parent's values under its fields instead of beside them. On a phone the dashboard does not scroll
sideways."""

from collections.abc import Callable
from decimal import Decimal

import pytest
from django.urls import reverse
from django.utils import timezone
from playwright.sync_api import Page, expect
from reviews.models import Review

from lfs.catalog.models import BackInStockSubscription, Category, Image, Product, Property, StaticBlock
from lfs.catalog.settings import PRODUCT_WITH_VARIANTS, PROPERTY_SELECT_FIELD, VARIANT
from lfs.core.models import Shop
from lfs.manufacturer.models import Manufacturer
from lfs.page.models import Page as ShopPage
from lfs.voucher.models import VoucherGroup
from tests_e2e.test_manage_phone_width import horizontal_overflow

HUGE = {"width": 2560, "height": 1300}
PHONE = {"width": 390, "height": 844}

# lfs-form-width: at most 48rem.
FORM_MAX_WIDTH = 48 * 16

# The widest visible field of the content: inputs, text areas, selects (also as Tom Select), TinyMCE editors and
# upload zones.
WIDEST_FIELD = """() => {
    const fields = document.querySelectorAll(
        'main input:not([type=checkbox]):not([type=radio]):not([type=hidden]), main textarea, main select,'
        + ' main .ts-wrapper, main .tox-tinymce, main .lfs-dropzone, main .dropzone');
    let widest = {width: 0, field: ''};
    for (const field of fields) {
        const box = field.getBoundingClientRect();
        if (box.width > widest.width) widest = {width: Math.round(box.width), field: field.name || field.className};
    }
    return widest;
}"""


def product_with_image() -> str:
    product = Product.objects.create(name="Rose Bush", slug="rose-bush", price=Decimal("12.50"))
    Image.objects.create(content=product, title="Rose")
    return reverse("lfs_manage_product_images", args=[product.id])


def variant() -> str:
    parent = Product.objects.create(name="Bench", slug="bench", price=Decimal("99"), sub_type=PRODUCT_WITH_VARIANTS)
    child = Product.objects.create(name="Bench oak", slug="bench-oak", parent=parent, sub_type=VARIANT)
    return reverse("lfs_manage_product_data", args=[child.id])


def review() -> str:
    product = Product.objects.create(name="Rose Bush", slug="rose-bush", price=Decimal("12.50"))
    return reverse("lfs_manage_review", args=[Review.objects.create(content=product, score=4, comment="Nice").id])


def select_property() -> str:
    prop = Property.objects.create(name="Colour", type=PROPERTY_SELECT_FIELD)
    prop.options.create(name="Red")
    return reverse("lfs_manage_property", args=[prop.id])


# The pages whose content is a single column of fields: a function that creates the object the page shows and
# returns its URL.
FORM_PAGES: dict[str, Callable[[], str]] = {
    "page data": lambda: reverse("lfs_manage_page", args=[ShopPage.objects.create(title="Imprint", slug="imprint").id]),
    "static block data": lambda: reverse("lfs_manage_static_block", args=[StaticBlock.objects.create(name="Info").id]),
    "category data": lambda: reverse("lfs_manage_category", args=[Category.objects.create(name="Roses", slug="r").id]),
    "manufacturer data": lambda: reverse(
        "lfs_manage_manufacturer", args=[Manufacturer.objects.create(name="Acme", slug="acme").id]
    ),
    "property data with options": select_property,
    "vouchers": lambda: reverse(
        "lfs_manage_voucher_group_vouchers", args=[VoucherGroup.objects.create(name="Spring").id]
    ),
    "review": review,
    "variant data": variant,
    "product categories filter": lambda: reverse(
        "lfs_manage_product_categories",
        args=[Product.objects.create(name="Rose Bush", slug="rose-bush", price=Decimal("12.50")).id],
    ),
    "product images upload": product_with_image,
    "image library upload": lambda: reverse("lfs_manage_images_list"),
}


@pytest.mark.parametrize("name", FORM_PAGES)
def test_forms_and_uploads_are_at_most_48rem_wide_on_a_huge_screen(manager_page: Page, shop: Shop, name: str) -> None:
    url = FORM_PAGES[name]()
    manager_page.set_viewport_size(HUGE)
    manager_page.goto(url)
    manager_page.wait_for_load_state("networkidle")  # TinyMCE and Tom Select are in place

    widest = manager_page.evaluate(WIDEST_FIELD)

    # One pixel for the borders Tom Select draws around its select in an input group.
    assert 0 < widest["width"] <= FORM_MAX_WIDTH + 1, widest


@pytest.mark.parametrize(("width", "expected"), [(800, 15 * 16), (1440, 0.22 * 1440), (2560, 22 * 16)])
def test_the_list_on_the_left_has_a_fixed_width(manager_page: Page, shop: Shop, width: int, expected: float) -> None:
    url = FORM_PAGES["page data"]()
    manager_page.set_viewport_size({"width": width, "height": 900})
    manager_page.goto(url)

    aside = manager_page.locator(".row > aside").first.bounding_box()
    main = manager_page.locator(".row > main").first.bounding_box()
    assert aside["width"] == pytest.approx(expected, abs=1)
    # The content takes the rest of the row.
    assert main["x"] + main["width"] == pytest.approx(width, abs=1)


def test_the_image_library_shows_more_columns_instead_of_bigger_cards(manager_page: Page, shop: Shop) -> None:
    for i in range(12):
        Image.objects.create(title=f"Image {i}")
    manager_page.set_viewport_size({"width": 1440, "height": 900})
    manager_page.goto(reverse("lfs_manage_images_list"))
    card = manager_page.locator("#files-list .card").first
    expect(card).to_be_visible()
    width_at_1440 = card.bounding_box()["width"]

    manager_page.set_viewport_size(HUGE)
    manager_page.goto(reverse("lfs_manage_images_list"))

    assert manager_page.locator("#files-list .card").first.bounding_box()["width"] <= width_at_1440 * 1.1


def test_a_variant_shows_its_parent_s_value_under_its_field(manager_page: Page, shop: Shop) -> None:
    manager_page.set_viewport_size(HUGE)
    manager_page.goto(variant())

    name = manager_page.locator('#product-data-form [name="name"]').bounding_box()
    parent_name = manager_page.locator("#product-data-form").get_by_text("Base product: Bench", exact=True)
    expect(parent_name).to_be_visible()
    box = parent_name.bounding_box()
    assert box["y"] >= name["y"] + name["height"]
    assert box["x"] == pytest.approx(name["x"], abs=1)


def test_the_dashboard_fits_into_a_phone(manager_page: Page, shop: Shop) -> None:
    long_name = "Garden gate made of larch planks, 100 x 100 cm, hinged on the right with a lock and a latch"
    product = Product.objects.create(
        name=long_name, slug="gate", active=True, manage_stock_amount=True, stock_amount=1, price=Decimal("249.90")
    )
    Review.objects.create(content=product, score=4, comment="Nice")
    BackInStockSubscription.objects.create(product=product, email="w@example.com", confirmed=timezone.now())
    manager_page.set_viewport_size(PHONE)

    manager_page.goto(reverse("lfs_manage_dashboard"))
    expect(manager_page.locator(".dashboard-cell[data-key]").first).to_be_visible()

    assert horizontal_overflow(manager_page) == []
