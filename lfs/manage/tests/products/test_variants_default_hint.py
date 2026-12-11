"""The Variants tab warns when category pages show the default variant (``Category variant`` ``Default``) but no
default variant is chosen, and says which variant the shop shows then."""

import pytest
from django.urls import reverse

from lfs.catalog.settings import CATEGORY_VARIANT_CHEAPEST_PRICE, CATEGORY_VARIANT_DEFAULT

pytestmark = pytest.mark.django_db

HINT = "No default variant is chosen"


def variants_tab(client, admin_user, product) -> str:
    """The HTML of the product's Variants tab as the manager sees it."""
    client.force_login(admin_user)
    return client.get(reverse("lfs_manage_product_variants", kwargs={"id": product.id})).content.decode()


@pytest.mark.parametrize("category_variant", [CATEGORY_VARIANT_DEFAULT, None])
def test_the_tab_warns_when_default_is_shown_but_no_default_variant_is_chosen(
    client, admin_user, product_with_variant, category_variant
):
    """A product whose category variant was never set (None) shows ``Default`` in the select and is treated so."""
    parent, _ = product_with_variant
    parent.category_variant = category_variant
    parent.save()

    html = variants_tab(client, admin_user, parent)

    assert 'class="alert alert-warning' in html
    assert HINT in html
    assert "first deliverable variant" in html


def test_the_tab_does_not_warn_when_a_default_variant_is_chosen(client, admin_user, product_with_variant):
    parent, variant = product_with_variant
    parent.category_variant = CATEGORY_VARIANT_DEFAULT
    parent.default_variant = variant
    parent.save()

    assert HINT not in variants_tab(client, admin_user, parent)


@pytest.mark.parametrize("category_variant", ["cheapest", "variant"])
def test_the_tab_does_not_warn_when_another_category_variant_is_set(
    client, admin_user, product_with_variant, category_variant
):
    parent, variant = product_with_variant
    parent.category_variant = CATEGORY_VARIANT_CHEAPEST_PRICE if category_variant == "cheapest" else variant.id
    parent.save()

    assert HINT not in variants_tab(client, admin_user, parent)
