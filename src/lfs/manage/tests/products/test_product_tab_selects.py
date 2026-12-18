"""The selects in a product's tabs are styled like the other form fields of the management interface (Bootstrap
``form-select``), not as plain browser selects."""

import re

import pytest
from django.urls import reverse


def select_classes(html: str, name: str) -> list[str]:
    """Return the CSS classes of the ``<select>`` of the field ``name`` in ``html``."""
    tag = re.search(r'<select[^>]*name="%s"[^>]*>' % name, html)
    assert tag, f"no select named {name}"
    classes = re.search(r'class="([^"]*)"', tag.group(0))
    return classes.group(1).split() if classes else []


@pytest.mark.django_db
@pytest.mark.parametrize("name", ["category_variant", "variants_display_type"])
def test_variants_tab_selects_are_styled(client, admin_user, product_with_variant, name: str):
    parent, _ = product_with_variant
    client.force_login(admin_user)

    html = client.get(reverse("lfs_manage_product_variants", kwargs={"id": parent.id})).content.decode()

    assert "form-select" in select_classes(html, name)


@pytest.mark.django_db
def test_category_variant_select_offers_the_four_settings_and_no_single_variants(
    client, admin_user, product_with_variant
):
    """Bug: the select listed the product's variants after the four settings; a chosen one was shown on category
    pages even when it was inactive. The settings are named for what they show."""
    parent, _ = product_with_variant
    client.force_login(admin_user)

    html = client.get(reverse("lfs_manage_product_variants", kwargs={"id": parent.id})).content.decode()

    select = re.search(r'<select[^>]*name="category_variant".*?</select>', html, re.S)[0]
    assert re.findall(r'<option value="([^"]*)"[^>]*>([^<]*)</option>', select) == [
        ("-1", "Default variant"),
        ("-2", "Variant with the cheapest price"),
        ("-3", "Variant with the cheapest base price"),
        ("-4", "From prices"),
    ]


@pytest.mark.django_db
def test_data_tab_template_select_is_styled(client, admin_user, product_with_variant):
    parent, _ = product_with_variant
    client.force_login(admin_user)

    html = client.get(reverse("lfs_manage_product_data", kwargs={"id": parent.id})).content.decode()

    assert "form-select" in select_classes(html, "template")
