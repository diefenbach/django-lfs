"""The data migration that moves the reviews of variants to their parents, which reviews of a product with variants
belong to; reviews of deleted products, of standard products and of variants without a parent stay where they are."""

import importlib

import pytest
from django.apps import apps
from django.contrib.contenttypes.models import ContentType
from reviews.models import Review

from lfs.catalog.models import Product
from lfs.catalog.settings import PRODUCT_WITH_VARIANTS, VARIANT

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("shop")]

move_variant_reviews_to_parent = importlib.import_module(
    "lfs.catalog.migrations.0023_move_variant_reviews_to_parent"
).move_variant_reviews_to_parent


@pytest.fixture
def shirt() -> Product:
    """An active product with variants with one active variant, "Shirt S"."""
    shirt = Product.objects.create(name="Shirt", slug="shirt", price=10, sub_type=PRODUCT_WITH_VARIANTS, active=True)
    Product.objects.create(name="Shirt S", slug="shirt-s", parent=shirt, sub_type=VARIANT, active=True)
    return shirt


def review(product: Product, score: float, comment: str = "") -> Review:
    """Store an active review of the product."""
    return Review.objects.create(
        content_type=ContentType.objects.get_for_model(Product),
        content_id=product.id,
        score=score,
        comment=comment,
        active=True,
    )


def test_the_migration_moves_variant_reviews_to_the_parent(shirt):
    variant = Product.objects.get(slug="shirt-s")
    moved = review(variant, 3)
    kept = review(shirt, 5)

    move_variant_reviews_to_parent(apps, None)

    assert Review.objects.get(pk=moved.pk).content_id == shirt.id
    assert Review.objects.get(pk=kept.pk).content_id == shirt.id


def test_the_migration_leaves_reviews_of_deleted_products_and_standard_products_alone(shirt):
    standard = Product.objects.create(name="Cap", slug="cap", active=True)
    of_standard = review(standard, 4)
    of_deleted = Review.objects.create(
        content_type=ContentType.objects.get_for_model(Product), content_id=999999, score=1, active=True
    )

    move_variant_reviews_to_parent(apps, None)

    assert Review.objects.get(pk=of_standard.pk).content_id == standard.id
    assert Review.objects.get(pk=of_deleted.pk).content_id == 999999


def test_the_migration_leaves_a_variant_without_parent_alone():
    orphan = Product.objects.create(name="Orphan", slug="orphan")
    # Saving a variant without parent fails, as older shops' data may still have one.
    Product.objects.filter(pk=orphan.pk).update(sub_type=VARIANT)
    of_orphan = review(orphan, 2)

    move_variant_reviews_to_parent(apps, None)

    assert Review.objects.get(pk=of_orphan.pk).content_id == orphan.id
