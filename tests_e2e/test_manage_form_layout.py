"""The sections of the management's forms on a wide screen are light cards with as much space below their last field
as above their heading."""

from django.urls import reverse
from playwright.sync_api import Page

from lfs.core.models import Shop

WIDE = {"width": 1440, "height": 900}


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
