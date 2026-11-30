"""The object cache of the shop (lfs_get_object, lfs_get_object_or_404) and the helpers around it: an object is read
from the database once, a change or deletion shows at once, and lookups by different fields do not mix up objects."""

import hashlib

import pytest
from django.core.cache import cache
from django.core.management import call_command
from django.http import Http404

from lfs.caching.utils import (
    clear_cache,
    delete_cache,
    get_cache_group_id,
    invalidate_cache_group_id,
    lfs_get_object,
    lfs_get_object_or_404,
)
from lfs.catalog.models import Category, Product

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def shop(settings, tmp_path):
    settings.MEDIA_ROOT = str(tmp_path)
    cache.clear()
    call_command("loaddata", "lfs_shop.xml", verbosity=0)


class TestLookup:
    def test_an_object_is_read_from_the_database_once(self, django_assert_num_queries):
        product = Product.objects.create(name="Spade", slug="spade")
        assert lfs_get_object_or_404(Product, slug="spade") == product

        with django_assert_num_queries(0):
            assert lfs_get_object_or_404(Product, slug="spade") == product
            assert lfs_get_object(Product, slug="spade") == product

    def test_a_missing_object_is_none_or_404(self):
        assert lfs_get_object(Product, slug="zażółćgęśląjaźń") is None
        with pytest.raises(Http404):
            lfs_get_object_or_404(Product, slug="zażółćgęśląjaźń")


class TestChangesShowAtOnce:
    @pytest.mark.parametrize("model, fields", [(Product, {"name": "Spade"}), (Category, {"name": "Tools"})])
    def test_the_old_slug_of_a_renamed_object_is_gone(self, model, fields):
        obj = model.objects.create(slug="old", **fields)
        lfs_get_object_or_404(model, slug="old")

        obj.slug = "new"
        obj.save()

        with pytest.raises(Http404):
            lfs_get_object_or_404(model, slug="old")
        assert lfs_get_object_or_404(model, slug="new") == obj


class TestHelpers:
    def test_delete_cache_deletes_the_plain_and_the_hashed_key(self):
        hashed = hashlib.md5(b"prefix-thing").hexdigest()
        cache.set("prefix-thing", 1)
        cache.set(hashed, 2)

        delete_cache("prefix-thing")

        assert (cache.get("prefix-thing"), cache.get(hashed)) == (None, None)

    def test_clear_cache_empties_the_cache(self):
        cache.set("a", 1)

        clear_cache()

        assert cache.get("a") is None

    def test_invalidating_a_group_gives_it_a_new_id(self):
        first = get_cache_group_id("properties-1")
        assert get_cache_group_id("properties-1") == first

        invalidate_cache_group_id("properties-1")

        assert get_cache_group_id("properties-1") == first + 1
        assert get_cache_group_id("properties-2") == 1
