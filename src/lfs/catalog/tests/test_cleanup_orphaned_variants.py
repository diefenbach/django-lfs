"""The command cleanup_orphaned_variants deletes variants whose parent product is gone (left behind by deleting a
product with variants before LFS 1.18.6), with their images, and leaves every other product alone."""

import io

import pytest
from django.core.management import call_command

from lfs.catalog.models import Image, Product
from lfs.catalog.settings import PRODUCT_WITH_VARIANTS, STANDARD_PRODUCT, VARIANT

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("shop")]


@pytest.fixture
def catalog() -> dict[str, Product]:
    """A product with a variant, a standard product and two orphaned variants, one of them with an image."""
    parent = Product.objects.create(name="Lamp", slug="lamp", sub_type=PRODUCT_WITH_VARIANTS)
    products = {
        "parent": parent,
        "variant": Product.objects.create(name="Lamp red", slug="lamp-red", sub_type=VARIANT, parent=parent),
        "standard": Product.objects.create(name="Chair", slug="chair", sub_type=STANDARD_PRODUCT),
        "orphan": Product.objects.create(
            name="Table oak", slug="table-oak", sku="T-OAK", sub_type=VARIANT, parent=parent
        ),
        "orphan2": Product.objects.create(name="Table ash", slug="table-ash", sub_type=VARIANT, parent=parent),
    }
    Image.objects.create(content=products["orphan"], title="Orphan image")
    # What deleting their parent left behind before variants were deleted with it.
    Product.objects.filter(slug__startswith="table-").update(parent=None)
    return products


def test_deletes_orphaned_variants_with_their_images_and_keeps_the_rest(catalog):
    out = io.StringIO()

    call_command("cleanup_orphaned_variants", stdout=out)

    assert sorted(Product.objects.values_list("slug", flat=True)) == ["chair", "lamp", "lamp-red"]
    assert not Image.objects.filter(title="Orphan image").exists()
    assert "Removed 2 variants without a parent product" in out.getvalue()


def test_dry_run_lists_the_orphaned_variants_and_deletes_nothing(catalog):
    out = io.StringIO()

    call_command("cleanup_orphaned_variants", "--dry-run", stdout=out)

    assert Product.objects.count() == 5
    assert f"#{catalog['orphan'].id} T-OAK Table oak" in out.getvalue()
    assert "Would remove 2 variants without a parent product" in out.getvalue()


def test_without_orphans_nothing_is_deleted(catalog):
    Product.objects.filter(slug__startswith="table-").delete()

    call_command("cleanup_orphaned_variants", stdout=io.StringIO())

    assert Product.objects.count() == 3
