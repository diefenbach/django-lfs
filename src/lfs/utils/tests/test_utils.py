"""The helpers of lfs.utils: reading the chosen property options of a variant form, scaling images into a box for
their thumbnails, and the command that fills a development shop with products."""

import io

import pytest
from django.core.management import call_command
from django.test import RequestFactory
from PIL import Image

from lfs.catalog.models import Category, Product
from lfs.utils.images import scale_to_max_size
from lfs.utils.misc import parse_properties


def test_parse_properties_reads_group_property_and_option_and_skips_other_fields():
    request = RequestFactory().post(
        "/", {"property_1|7": "3", "property_0|8": "5", "property": "x", "quantity": "2", "product_id": "9"}
    )

    assert sorted(parse_properties(request)) == ["0|8|5", "1|7|3"]


@pytest.mark.parametrize(
    "size, box, expected",
    [((800, 400), (200, 200), (200, 100)), ((400, 800), (200, 200), (100, 200)), ((300, 300), (100, 50), (50, 50))],
)
def test_scale_to_max_size_fits_the_image_into_the_box_keeping_its_proportions(size, box, expected):
    assert scale_to_max_size(Image.new("RGB", size), *box).size == expected


@pytest.mark.django_db
def test_lfs_generate_products_fills_four_categories_with_products(settings, tmp_path):
    settings.MEDIA_ROOT = str(tmp_path)
    call_command("loaddata", "lfs_shop.xml", verbosity=0)
    Product.objects.create(name="Old", slug="old")

    call_command("lfs_generate_products", stdout=io.StringIO())

    assert not Product.objects.filter(slug="old").exists()
    assert Category.objects.get(slug="dresses").products.filter(active=True).count() == 19
    assert {c.slug for c in Category.objects.filter(products__isnull=False).distinct()} == {
        "pants-woman",
        "dresses",
        "pullover",
        "pants-men",
    }
    assert not Product.objects.filter(images__isnull=True).exists()
