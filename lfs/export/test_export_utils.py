"""Registering export scripts and finding which variants a product's category exports."""

import pytest
from django.core.cache import cache
from django.core.management import call_command

from lfs.catalog.models import Category, Product
from lfs.export.generic import export as generic_export
from lfs.export.models import CategoryOption, Export, Script
from lfs.export.settings import CATEGORY_VARIANTS_ALL
from lfs.export.utils import get_variants_option, register

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def shop():
    """LFS's default shop; categories are cached by id, which repeat after a test's rollback."""
    cache.clear()
    call_command("loaddata", "lfs_shop.xml", verbosity=0)


def test_registering_a_script_twice_stores_it_once():
    register(generic_export, "Generic")
    register(generic_export, "Generic")

    assert list(Script.objects.values_list("module", "method", "name")) == [("lfs.export.generic", "export", "Generic")]


def test_the_variants_option_comes_from_the_nearest_category_that_has_one():
    garden = Category.objects.create(name="Garden", slug="garden")
    roses = Category.objects.create(name="Roses", slug="roses", parent=garden)
    product = Product.objects.create(name="Rose Bush", slug="rose-bush")
    product.categories.set([roses])
    export = Export.objects.create(name="Feed", slug="feed")

    assert get_variants_option(export, product) is None

    CategoryOption.objects.create(category=garden, export=export, variants_option=CATEGORY_VARIANTS_ALL)

    assert get_variants_option(export, product) == CATEGORY_VARIANTS_ALL
