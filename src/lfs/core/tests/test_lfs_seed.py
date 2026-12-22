"""lfs_seed fills a shop that lfs_init has just set up with the demo data (products with variants and drawn
pictures, orders, reviews), and refuses to touch a database without a shop or a catalog that has products."""

import datetime

import pytest
from django.contrib.auth.models import User
from django.core.management import call_command
from django.core.management.base import CommandError
from django.utils import timezone
from reviews.models import Review

from lfs.catalog.models import Category, Image, Product
from lfs.catalog.settings import PRODUCT_WITH_VARIANTS, VARIANT
from lfs.core.models import Shop
from lfs.order.models import Order
from lfs.order_numbers.models import OrderNumberGenerator
from lfs.voucher.models import Voucher

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("media_root")]


def test_seed_fills_a_new_shop_with_the_demo_data():
    """One test for the whole demo shop: a run draws 97 pictures with their thumbnails and takes seconds."""
    call_command("lfs_init")
    before = timezone.now()
    call_command("lfs_seed")
    after = timezone.now()

    # Products with their variants, and a picture on disk for each
    assert Product.objects.exclude(sub_type=VARIANT).count() == 35
    assert Product.objects.filter(sub_type=VARIANT).count() == 62
    assert Image.objects.count() == 97
    assert all(image.image.storage.exists(image.image.name) for image in Image.objects.all())
    dress = Product.objects.get(slug="linen-summer-dress")
    assert dress.sub_type == PRODUCT_WITH_VARIANTS
    assert dress.variants.count() == 9
    assert dress.variants.filter(stock_amount=0).count() == 1

    # Orders spread over the last five months, up to the run, and reviews
    assert Order.objects.count() == 40
    assert all(order.items.exists() for order in Order.objects.all())
    created = list(Order.objects.values_list("created", flat=True))
    assert all(before - datetime.timedelta(days=152) <= c <= after for c in created)
    assert min(created) < before - datetime.timedelta(days=30)
    assert Review.objects.filter(active=True).count() == 6

    # The orders add up as LFS calculates them: totals are the sums of the rounded lines and shipping
    for order in Order.objects.all():
        items = list(order.items.all())
        assert all(item.price_net + item.tax == item.price_gross for item in items)
        assert order.price == sum(item.price_gross for item in items) + order.shipping_price
        assert order.tax == sum(item.tax for item in items) + order.shipping_tax

    # The shop's order numbers continue after the demo orders
    assert OrderNumberGenerator.objects.get(id="order_number").get_next() == 10041

    # Shop, categories and voucher, but no login
    assert Shop.objects.get().name == "Demo Shop"
    assert set(Category.objects.values_list("slug", flat=True)) == {"women", "men", "shoes", "accessories", "sale"}
    assert Voucher.objects.filter(number="WELCOME10").exists()
    assert not User.objects.exists()


def test_seed_refuses_a_database_without_a_shop():
    with pytest.raises(CommandError, match="lfs_init"):
        call_command("lfs_seed")

    assert not Product.objects.exists()


def test_seed_refuses_a_catalog_that_has_products():
    call_command("lfs_init")
    Product.objects.create(name="Real product", slug="real-product")

    with pytest.raises(CommandError, match="already has products"):
        call_command("lfs_seed")

    assert list(Product.objects.values_list("slug", flat=True)) == ["real-product"]
    assert not Category.objects.exists()
