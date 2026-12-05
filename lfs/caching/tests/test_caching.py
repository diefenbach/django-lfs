"""The object cache of the shop (lfs_get_object, lfs_get_object_or_404) and the helpers around it: an object is read
from the database once, a change or deletion shows at once, and lookups by different fields do not mix up objects."""

import hashlib

import pytest
from django.core.cache import cache
from django.core.files.base import ContentFile
from django.http import Http404

from lfs.addresses.models import Address
from lfs.caching.utils import (
    clear_cache,
    delete_cache,
    get_cache_group_id,
    invalidate_cache_group_id,
    lfs_get_object,
    lfs_get_object_or_404,
)
from lfs.catalog.models import Category, File, Image, Product
from lfs.catalog.settings import PRODUCT_WITH_VARIANTS, VARIANT
from lfs.manufacturer.models import Manufacturer
from lfs.order.models import Order, OrderItem
from lfs.order.settings import PAID
from lfs.page.models import Page

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("shop", "media_root")]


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

    def test_lookups_by_id_and_by_slug_do_not_mix_up_objects(self):
        first = Product.objects.create(name="First", slug="first")
        numbered = Product.objects.create(name="Numbered", slug=str(first.pk))

        assert lfs_get_object_or_404(Product, pk=first.pk) == first
        assert lfs_get_object_or_404(Product, slug=str(first.pk)) == numbered
        assert lfs_get_object(Product, slug=str(first.pk)) == numbered


class TestChangesShowAtOnce:
    def test_a_changed_manufacturer(self):
        maker = Manufacturer.objects.create(name="Maker", slug="maker")
        lfs_get_object_or_404(Manufacturer, slug="maker")

        maker.name = "Renamed"
        maker.save()

        assert lfs_get_object_or_404(Manufacturer, slug="maker").name == "Renamed"
        assert lfs_get_object_or_404(Manufacturer, pk=maker.pk).name == "Renamed"

    def test_an_order_paid_outside_the_management(self):
        order = Order.objects.create(
            invoice_address=Address.objects.create(), shipping_address=Address.objects.create()
        )
        lfs_get_object_or_404(Order, pk=order.pk)

        order.state = PAID
        order.save()

        assert lfs_get_object_or_404(Order, pk=order.pk).state == PAID

    def test_a_replaced_download_file(self):
        manual = File.objects.create(title="Manual", slug="manual")
        manual.file.save("v1.pdf", ContentFile(b"%PDF 1"))
        lfs_get_object_or_404(File, pk=manual.pk)

        manual.file.save("v2.pdf", ContentFile(b"%PDF 2"))

        assert lfs_get_object_or_404(File, pk=manual.pk).file.name == manual.file.name

    def test_a_deleted_page_is_gone(self):
        page = Page.objects.create(title="Imprint", slug="imprint", active=True)
        lfs_get_object_or_404(Page, slug="imprint")

        page.delete()

        with pytest.raises(Http404):
            lfs_get_object_or_404(Page, slug="imprint")

    @pytest.mark.parametrize(
        "model, fields",
        [
            (Product, {"name": "Spade"}),
            (Category, {"name": "Tools"}),
            (Manufacturer, {"name": "Maker"}),
            (Page, {"title": "Imprint", "active": True}),
        ],
    )
    def test_the_old_slug_of_a_renamed_object_is_gone(self, model, fields):
        obj = model.objects.create(slug="old", **fields)
        lfs_get_object_or_404(model, slug="old")

        obj.slug = "new"
        obj.save()

        with pytest.raises(Http404):
            lfs_get_object_or_404(model, slug="old")
        assert lfs_get_object_or_404(model, slug="new") == obj


class TestTopsellerCache:
    def test_an_order_item_clears_the_topsellers_of_its_products_categories(self, settings):
        prefix = settings.CACHE_MIDDLEWARE_KEY_PREFIX
        tools = Category.objects.create(name="Tools", slug="tools")
        spade = Product.objects.create(name="Spade", slug="spade")
        tools.products.add(spade)
        order = Order.objects.create(
            invoice_address=Address.objects.create(), shipping_address=Address.objects.create()
        )
        cache.set("%s-topseller" % prefix, ["old"])
        cache.set("%s-topseller-%s" % (prefix, tools.id), ["old"])

        OrderItem.objects.create(order=order, product=spade)

        assert cache.get("%s-topseller" % prefix) is None
        assert cache.get("%s-topseller-%s" % (prefix, tools.id)) is None

    def test_an_order_item_whose_product_is_gone_clears_the_topsellers(self, settings):
        prefix = settings.CACHE_MIDDLEWARE_KEY_PREFIX
        order = Order.objects.create(
            invoice_address=Address.objects.create(), shipping_address=Address.objects.create()
        )
        cache.set("%s-topseller" % prefix, ["old"])

        OrderItem.objects.create(order=order, product=None, product_name="Deleted")

        assert cache.get("%s-topseller" % prefix) is None


class TestProductImages:
    """Product.get_images() keeps a product's images in the cache; adding, changing or deleting an image must show at
    once, also when the product itself is not saved."""

    @pytest.fixture(autouse=True)
    def locmem_cache(self, settings) -> None:
        """A real cache: with a dummy cache nothing is kept, and these tests would pass without the fix."""
        settings.CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
        cache.clear()

    def titles(self, product: Product) -> list[str]:
        return [image.title for image in Product.objects.get(pk=product.pk).get_images()]

    def test_a_deleted_image_is_gone(self):
        product = Product.objects.create(name="Spade", slug="spade")
        first = Image.objects.create(content=product, title="first", position=10)
        Image.objects.create(content=product, title="second", position=20)
        assert self.titles(product) == ["first", "second"]

        first.delete()

        assert self.titles(product) == ["second"]

    def test_an_added_image_shows(self):
        product = Product.objects.create(name="Spade", slug="spade")
        assert self.titles(product) == []

        Image.objects.create(content=product, title="new", position=10)

        assert self.titles(product) == ["new"]

    def test_a_changed_image_shows(self):
        product = Product.objects.create(name="Spade", slug="spade")
        image = Image.objects.create(content=product, title="old", position=10)
        assert self.titles(product) == ["old"]

        image.title = "new"
        image.save()

        assert self.titles(product) == ["new"]

    def test_a_variant_without_own_images_loses_a_deleted_image_of_its_parent(self):
        parent = Product.objects.create(name="Spade", slug="spade", sub_type=PRODUCT_WITH_VARIANTS)
        variant = Product.objects.create(name="Small", slug="small", sub_type=VARIANT, parent=parent, active=True)
        image = Image.objects.create(content=parent, title="parent", position=10)
        assert self.titles(variant) == ["parent"]

        image.delete()

        assert self.titles(variant) == []


class TestHelpers:
    def test_delete_cache_deletes_the_plain_and_the_hashed_key(self):
        hashed = hashlib.md5(b"prefix-thing", usedforsecurity=False).hexdigest()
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
