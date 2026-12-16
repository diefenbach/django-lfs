"""The data migration that turns a category variant naming a single variant (no longer offered) into ``Default
variant``, whether that variant is active, inactive or gone; the other settings stay."""

import importlib

import pytest
from django.apps import apps

from lfs.catalog.models import Product
from lfs.catalog.settings import (
    CATEGORY_VARIANT_CHEAPEST_PRICE,
    CATEGORY_VARIANT_CHEAPEST_PRICES,
    CATEGORY_VARIANT_DEFAULT,
    PRODUCT_WITH_VARIANTS,
    VARIANT,
)

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("shop")]

single_variants_to_default = importlib.import_module(
    "lfs.catalog.migrations.0028_category_variant_single_variants_to_default"
).single_variants_to_default


def product(slug: str, category_variant: int | None) -> Product:
    return Product.objects.create(
        name=slug, slug=slug, sub_type=PRODUCT_WITH_VARIANTS, category_variant=category_variant
    )


def test_a_single_variant_becomes_the_default_variant_setting_whether_it_is_active_inactive_or_gone():
    names_active = product("names-active", None)
    names_inactive = product("names-inactive", None)
    active = Product.objects.create(name="a", slug="a", sub_type=VARIANT, parent=names_active, active=True)
    inactive = Product.objects.create(name="i", slug="i", sub_type=VARIANT, parent=names_inactive, active=False)
    Product.objects.filter(pk=names_active.pk).update(category_variant=active.pk)
    Product.objects.filter(pk=names_inactive.pk).update(category_variant=inactive.pk)
    names_missing = product("names-missing", 999999)

    single_variants_to_default(apps, None)

    for parent in (names_active, names_inactive, names_missing):
        parent.refresh_from_db()
        assert parent.category_variant == CATEGORY_VARIANT_DEFAULT


def test_the_four_settings_and_no_setting_are_left_alone():
    settings = [None, CATEGORY_VARIANT_DEFAULT, CATEGORY_VARIANT_CHEAPEST_PRICE, -3, CATEGORY_VARIANT_CHEAPEST_PRICES]
    for i, value in enumerate(settings):
        product(f"p{i}", value)

    single_variants_to_default(apps, None)

    assert [p.category_variant for p in Product.objects.order_by("slug")] == settings
