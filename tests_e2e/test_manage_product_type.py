"""A shop manager changes the type of a product on its data tab; leaving "Product with variants" asks first and
keeps the variants, which the shop then no longer shows."""

import pytest
from playwright.sync_api import Page, expect

from lfs.catalog.models import Product
from lfs.catalog.settings import PRODUCT_WITH_VARIANTS, STANDARD_PRODUCT, VARIANT
from lfs.tax.models import Tax


@pytest.fixture
def lamp(tax: Tax) -> Product:
    """An active lamp with two active variants."""
    lamp = Product.objects.create(
        name="Lamp", slug="lamp", price=20, tax=tax, active=True, sub_type=PRODUCT_WITH_VARIANTS
    )
    for colour in ("Brass", "Steel"):
        Product.objects.create(
            name=f"{colour} lamp", slug=f"lamp-{colour.lower()}", sub_type=VARIANT, parent=lamp, active=True
        )
    return lamp


def test_manager_changes_a_product_with_variants_to_a_standard_product_after_confirming(
    manager_page: Page, visitor_page: Page, lamp: Product
) -> None:
    manager_page.goto(f"/manage/product/{lamp.id}/data/")
    tabs = manager_page.locator("#productTabs")
    expect(tabs.get_by_role("tab", name="Variants")).to_be_visible()

    form = manager_page.locator("#product-data-form")
    form.get_by_label("Product type*", exact=True).select_option(label="Standard")
    # A mark on the loaded page: it is gone if the page is posted and loaded again before the dialog opens.
    manager_page.evaluate("window.notReloaded = true")
    form.get_by_role("button", name="Save").click()

    dialog = manager_page.locator("#lfs-modal-lg")
    expect(dialog).to_be_visible()
    expect(dialog.locator(".modal-title")).to_have_text("Change product type")
    assert manager_page.evaluate("window.notReloaded") is True
    expect(dialog).to_contain_text(
        "This product has 2 variants. They stay stored but are no longer shown in the shop; switching back to "
        '"Product with variants" shows them again.'
    )

    # Cancelling sends nothing: the page stays as it is, with the manager's choice.
    dialog.get_by_role("button", name="Cancel").click()
    expect(dialog).to_be_hidden()
    assert manager_page.evaluate("window.notReloaded") is True
    expect(form.get_by_label("Product type*", exact=True)).to_have_value(STANDARD_PRODUCT)
    lamp.refresh_from_db()
    assert lamp.sub_type == PRODUCT_WITH_VARIANTS

    form.get_by_role("button", name="Save").click()
    dialog.get_by_role("button", name="Change type").click()

    expect(manager_page.get_by_text("Product data has been saved.")).to_be_visible()
    expect(form.get_by_label("Product type*", exact=True)).to_have_value(STANDARD_PRODUCT)
    expect(tabs.get_by_role("tab", name="Variants")).to_have_count(0)
    lamp.refresh_from_db()
    assert lamp.sub_type == STANDARD_PRODUCT
    assert lamp.variants.count() == 2

    assert visitor_page.goto("/product/lamp-brass/").status == 404
    assert visitor_page.goto("/product/lamp/").status == 200


def test_manager_changes_a_standard_product_without_being_asked(manager_page: Page, tax: Tax) -> None:
    spade = Product.objects.create(name="Spade", slug="spade", price=10, tax=tax, active=True)
    manager_page.goto(f"/manage/product/{spade.id}/data/")

    form = manager_page.locator("#product-data-form")
    form.get_by_label("Product type*", exact=True).select_option(label="Product with variants")
    form.get_by_role("button", name="Save").click()

    expect(manager_page.get_by_text("Product data has been saved.")).to_be_visible()
    expect(manager_page.locator("#productTabs").get_by_role("tab", name="Variants")).to_be_visible()
    spade.refresh_from_db()
    assert spade.sub_type == PRODUCT_WITH_VARIANTS
