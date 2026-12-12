"""The XML sitemap at /sitemap.xml lists what a visitor can open: the shop, active products without their variants,
categories, active pages, manufacturers with active products and the views without a model."""

import re

import pytest

from lfs.catalog.models import Category, Product
from lfs.catalog.settings import PRODUCT_WITH_VARIANTS, VARIANT
from lfs.manufacturer.models import Manufacturer
from lfs.page.models import Page

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("shop")]


def locations(client):
    content = client.get("/sitemap.xml").content.decode()
    return set(re.findall(r"<loc>http://example.com(.*?)</loc>", content))


def test_the_sitemap_lists_what_a_visitor_can_open(client):
    Category.objects.create(name="Shirts", slug="shirts")
    parent = Product.objects.create(name="Shirt", slug="shirt", active=True, sub_type=PRODUCT_WITH_VARIANTS)
    Product.objects.create(name="Shirt S", slug="shirt-s", active=True, sub_type=VARIANT, parent=parent)
    Product.objects.create(name="Old", slug="old", active=False)
    Page.objects.create(title="Imprint", slug="imprint", active=True)
    Page.objects.create(title="Draft", slug="draft", active=False)

    found = locations(client)

    assert {"/", "/category-shirts/", "/product/shirt/", "/page/imprint/", "/manufacturers/", "/contact/"} <= found
    assert not {"/product/shirt-s/", "/product/old/", "/page/draft/"} & found


def test_only_manufacturers_with_active_products_are_listed(client):
    auma = Manufacturer.objects.create(name="auma", slug="auma")
    Product.objects.create(name="Zaun", slug="zaun", active=True, manufacturer=auma)
    remmers = Manufacturer.objects.create(name="Remmers", slug="remmers")
    Product.objects.create(name="Lasur", slug="lasur", active=False, manufacturer=remmers)
    Manufacturer.objects.create(name="menz", slug="menz")

    found = locations(client)

    assert "/manufacturer-auma/" in found
    assert not {"/manufacturer-remmers/", "/manufacturer-menz/"} & found


def test_a_products_lastmod_is_its_last_change(client):
    product = Product.objects.create(name="Shirt", slug="shirt", active=True)
    # 00:30 in Berlin is still the day before in UTC: the date is the shop's, not UTC's.
    Product.objects.filter(pk=product.pk).update(
        creation_date="2020-01-01T00:00:00Z", modification_date="2020-06-30T22:30:00Z"
    )

    content = client.get("/sitemap.xml").content.decode()
    entry = re.search(r"<url><loc>http://example.com/product/shirt/</loc><lastmod>(.*?)</lastmod>", content)

    assert entry.group(1) == "2020-07-01"


def test_lfs_sitemaps_sets_priority_frequency_and_protocol(client, settings):
    Product.objects.create(name="Shirt", slug="shirt", active=True)
    Category.objects.create(name="Shirts", slug="shirts")
    settings.LFS_SITEMAPS = {"product": {"priority": 0.3, "changefreq": "daily", "protocol": "https"}}

    content = client.get("/sitemap.xml").content.decode()

    product = re.search(r"<url><loc>(https?)://example.com/product/shirt/</loc>.*?</url>", content).group(0)
    category = re.search(r"<url><loc>(https?)://example.com/category-shirts/</loc>.*?</url>", content).group(0)
    assert product.startswith("<url><loc>https://")
    assert "<changefreq>daily</changefreq><priority>0.3</priority>" in product
    assert category.startswith("<url><loc>http://")
    assert "<changefreq>weekly</changefreq><priority>0.5</priority>" in category
