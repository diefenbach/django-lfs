"""lfs_regenerate_thumbs creates the thumbnails that are missing on disk, e.g. after LFS_THUMBNAIL_SIZES changed,
and leaves existing ones alone."""

import io
import os

import pytest
from django.core.cache import cache
from django.core.files.base import ContentFile
from django.core.management import call_command
from PIL import Image as PILImage

from lfs.catalog.models import Category, Image
from lfs.catalog.settings import THUMBNAIL_SIZES
from lfs.core.models import Shop

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def shop(settings, tmp_path):
    """LFS's default shop, files stored in a temporary folder."""
    settings.MEDIA_ROOT = str(tmp_path)
    cache.clear()
    call_command("loaddata", "lfs_shop.xml", verbosity=0)


def jpeg(size=(500, 500)):
    data = io.BytesIO()
    PILImage.new("RGB", size, "red").save(data, "JPEG")
    return ContentFile(data.getvalue())


def thumbnails(field_file, sizes):
    base, ext = os.path.splitext(field_file.path)
    return {(w, h): f"{base}.{w}x{h}{ext}" for w, h in sizes}


def regenerate():
    out = io.StringIO()
    err = io.StringIO()
    call_command("lfs_regenerate_thumbs", stdout=out, stderr=err)
    return out.getvalue(), err.getvalue()


def test_missing_thumbnails_of_product_and_category_images_are_created():
    image = Image(title="Photo")
    image.image.save("photo.jpg", jpeg())
    category = Category.objects.create(name="Shirts", slug="shirts")
    category.image.save("shirts.jpg", jpeg())
    files = list(thumbnails(image.image, THUMBNAIL_SIZES).values()) + list(
        thumbnails(category.image, THUMBNAIL_SIZES).values()
    )
    for path in files:
        os.remove(path)

    regenerate()

    assert all(os.path.exists(path) for path in files)
    with PILImage.open(thumbnails(image.image, [(200, 200)])[(200, 200)]) as thumb:
        assert thumb.size == (200, 200)


def test_existing_thumbnails_are_left_alone():
    image = Image(title="Photo")
    image.image.save("photo.jpg", jpeg())
    existing = thumbnails(image.image, [(100, 100)])[(100, 100)]
    with open(existing, "wb") as f:
        f.write(b"kept")
    before = sorted(os.listdir(os.path.dirname(existing)))

    regenerate()

    with open(existing, "rb") as f:
        assert f.read() == b"kept"
    assert sorted(os.listdir(os.path.dirname(existing))) == before


def test_the_shop_image_gets_only_the_sizes_of_its_own_field():
    shop = Shop.objects.get()
    shop.image.save("logo.jpg", jpeg())
    own_sizes = shop._meta.get_field("image").sizes
    other_sizes = [size for size in THUMBNAIL_SIZES if size not in own_sizes]
    assert other_sizes

    regenerate()

    assert all(os.path.exists(path) for path in thumbnails(shop.image, own_sizes).values())
    assert not any(os.path.exists(path) for path in thumbnails(shop.image, other_sizes).values())


def test_an_image_missing_on_disk_is_reported_and_the_others_are_still_regenerated():
    category = Category.objects.create(name="Shirts", slug="shirts")
    category.image.save("shirts.jpg", jpeg())
    for path in [category.image.path, *thumbnails(category.image, THUMBNAIL_SIZES).values()]:
        os.remove(path)
    image = Image(title="Photo")
    image.image.save("photo.jpg", jpeg())
    files = thumbnails(image.image, THUMBNAIL_SIZES).values()
    for path in files:
        os.remove(path)

    _, err = regenerate()

    assert "shirts.jpg" in err
    assert all(os.path.exists(path) for path in files)
