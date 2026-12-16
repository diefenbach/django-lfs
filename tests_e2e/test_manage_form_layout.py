"""The layout of the management's forms on a wide screen: a product's data form is as narrow as the other forms and
its fields are equally wide, and form sections are light cards with as much space below their last field as above
their heading."""

from decimal import Decimal

from django.urls import reverse
from playwright.sync_api import Page

from lfs.catalog.models import Product
from lfs.core.models import Shop

WIDE = {"width": 1440, "height": 900}

# lfs-form-width: at most 48rem.
FORM_MAX_WIDTH = 48 * 16


def form_width(page: Page) -> float:
    return page.locator("#product-data-form").bounding_box()["width"]


def field_width(page: Page, name: str) -> float:
    return page.locator(f'#product-data-form [name="{name}"]').bounding_box()["width"]


def test_product_data_form_is_narrow_and_its_fields_equally_wide(manager_page: Page, shop: Shop) -> None:
    product = Product.objects.create(name="Rose Bush", slug="rose-bush", price=Decimal("12.50"))
    manager_page.set_viewport_size(WIDE)
    manager_page.goto(reverse("lfs_manage_product_data", args=[product.id]))

    assert form_width(manager_page) <= FORM_MAX_WIDTH
    widths = {name: field_width(manager_page, name) for name in ["name", "slug", "sku", "manufacturer", "price"]}
    assert len(set(widths.values())) == 1, widths


SECTIONS = """() => [...document.querySelectorAll('fieldset.lfs-form-section')].map(section => {
    const style = getComputedStyle(section);
    const box = section.getBoundingClientRect();
    const legend = section.querySelector(':scope > legend').getBoundingClientRect();
    const last = section.lastElementChild.getBoundingClientRect();
    return {
        border: style.borderTopColor,
        above: Math.round(legend.top - box.top),
        below: Math.round(box.bottom - last.bottom),
    };
})"""


def test_form_sections_are_light_cards_with_even_inner_space(manager_page: Page, shop: Shop) -> None:
    manager_page.set_viewport_size(WIDE)
    manager_page.goto(reverse("lfs_manage_shop_default_values"))
    light = manager_page.evaluate("getComputedStyle(document.body).getPropertyValue('--bs-border-color').trim()")
    light_rgb = manager_page.evaluate(
        "c => { const e = document.createElement('div'); e.style.color = c; document.body.append(e);"
        " const rgb = getComputedStyle(e).color; e.remove(); return rgb; }",
        light,
    )

    sections = manager_page.evaluate(SECTIONS)

    assert len(sections) == 3
    for section in sections:
        assert section["border"] == light_rgb
        assert section["above"] == section["below"], section
