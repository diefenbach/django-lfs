"""The Variants tab warns when the chosen default variant is not deliverable while category pages show the default
variant (``Category variant`` ``Default`` or ``Cheapest prices``): the shop then shows the product as not
deliverable. Without a chosen default variant the shop shows the first deliverable one, so there is nothing to warn
about. The warning follows the saved settings."""

import pytest
from django.urls import reverse

from lfs.catalog.models import Product
from lfs.catalog.settings import (
    CATEGORY_VARIANT_CHEAPEST_BASE_PRICE,
    CATEGORY_VARIANT_CHEAPEST_PRICE,
    CATEGORY_VARIANT_CHEAPEST_PRICES,
    CATEGORY_VARIANT_DEFAULT,
)

pytestmark = pytest.mark.django_db

HINT = "is not deliverable, so category pages"


def variants_tab(client, admin_user, product) -> str:
    """The HTML of the product's Variants tab as the manager sees it."""
    client.force_login(admin_user)
    return client.get(reverse("lfs_manage_product_variants", kwargs={"id": product.id})).content.decode()


def sell_out(variant: Product) -> None:
    """Sells the whole stock of the variant, as an order does."""
    variant.manage_stock_amount = True
    variant.stock_amount = 0
    variant.save()


def choose(parent: Product, category_variant: int | None, default_variant: Product | None) -> None:
    parent.category_variant = category_variant
    parent.default_variant = default_variant
    parent.save()


@pytest.mark.parametrize("category_variant", [CATEGORY_VARIANT_DEFAULT, None, CATEGORY_VARIANT_CHEAPEST_PRICES])
def test_the_tab_warns_when_the_chosen_default_variant_is_not_deliverable(
    client, admin_user, product_with_variant, category_variant
):
    """A product whose category variant was never set (None) shows ``Default`` in the select and is treated so;
    ``Cheapest prices`` shows the default variant's name, image and deliverability."""
    parent, variant = product_with_variant
    choose(parent, category_variant, variant)
    sell_out(variant)

    html = variants_tab(client, admin_user, parent)

    assert 'class="alert alert-warning' in html
    assert HINT in html
    assert "“Automatic”" in html.split(HINT, 1)[1]


def test_the_tab_does_not_warn_when_the_chosen_default_variant_is_deliverable(client, admin_user, product_with_variant):
    parent, variant = product_with_variant
    choose(parent, CATEGORY_VARIANT_DEFAULT, variant)

    assert "alert-warning" not in variants_tab(client, admin_user, parent)


def test_the_tab_does_not_warn_without_a_chosen_default_variant(client, admin_user, product_with_variant):
    """The shop shows the first deliverable variant then, and the only variant being sold out is no reason to warn."""
    parent, variant = product_with_variant
    choose(parent, CATEGORY_VARIANT_DEFAULT, None)
    sell_out(variant)

    assert "alert-warning" not in variants_tab(client, admin_user, parent)


@pytest.mark.parametrize("category_variant", [CATEGORY_VARIANT_CHEAPEST_PRICE, CATEGORY_VARIANT_CHEAPEST_BASE_PRICE])
def test_the_tab_does_not_warn_when_category_pages_do_not_show_the_default_variant(
    client, admin_user, product_with_variant, category_variant
):
    parent, variant = product_with_variant
    choose(parent, category_variant, variant)
    sell_out(variant)

    assert "alert-warning" not in variants_tab(client, admin_user, parent)


def test_the_tab_warns_when_the_saved_default_variant_is_inactive(client, admin_user, product_with_variant):
    """Bug: an inactive default variant saved before (or by an import) went unnoticed. The shop passes over it like
    "Automatic", so only this warning is shown, not the one about deliverability."""
    parent, variant = product_with_variant
    choose(parent, CATEGORY_VARIANT_DEFAULT, variant)
    sell_out(variant)
    variant.active = False
    variant.save()

    html = variants_tab(client, admin_user, parent)

    assert "is inactive" in html
    assert HINT not in html
