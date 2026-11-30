"""The shop's search and live search: what they find (active products by their texts, a product once even if its
variants match too), in which order, page by page; accents are ignored only on PostgreSQL (unaccent)."""

import json

import pytest
from django.core.cache import cache
from django.core.management import call_command
from django.urls import reverse

from lfs.catalog.models import Product
from lfs.catalog.settings import PRODUCT_WITH_VARIANTS, VARIANT
from lfs.manufacturer.models import Manufacturer

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def shop():
    cache.clear()
    call_command("loaddata", "lfs_shop.xml", verbosity=0)


def product(name, **fields):
    fields.setdefault("active", True)
    return Product.objects.create(name=name, slug=name.lower().replace(" ", "-"), price=10, **fields)


def found(client, q, **params):
    response = client.get(reverse("lfs_search"), {"q": q, **params})
    return [p.name for p in response.context["products"]] if "products" in response.context else []


def test_active_products_are_found_by_name_texts_manufacturer_and_its_sku(client):
    product("Garden spade")
    product("Trowel", short_description="small garden tool")
    product("Rake", description="for the garden")
    product("Hoe", manufacturer=Manufacturer.objects.create(name="Gardena", slug="gardena"))
    product("Shears", sku_manufacturer="GARDEN-7")
    product("Garden hose", active=False)
    product("Kitchen knife")

    assert sorted(found(client, "garden")) == ["Garden spade", "Hoe", "Rake", "Shears", "Trowel"]


def test_a_product_is_found_once_also_when_its_variants_match(client):
    shirt = product("Shirt", sub_type=PRODUCT_WITH_VARIANTS)
    product("Shirt red", sub_type=VARIANT, parent=shirt)
    product("Shirt blue", sub_type=VARIANT, parent=shirt)

    assert found(client, "shirt") == ["Shirt"]
    assert found(client, "red") == ["Shirt"]


def test_an_inactive_variant_does_not_find_its_product(client):
    shirt = product("Shirt", sub_type=PRODUCT_WITH_VARIANTS)
    product("Shirt red", sub_type=VARIANT, parent=shirt, active=False)

    assert found(client, "red") == []


def test_a_matching_variant_of_an_inactive_product_finds_nothing(client):
    shirt = product("Shirt", sub_type=PRODUCT_WITH_VARIANTS, active=False)
    product("Shirt red", sub_type=VARIANT, parent=shirt)

    assert found(client, "red") == []


def test_the_shops_default_sorting_applies_until_the_customer_chooses_one(client, settings):
    settings.LFS_PRODUCTS_SORTING = "-name"
    for name in ("Apple box", "Cherry box", "Banana box"):
        product(name)

    assert found(client, "box") == ["Cherry box", "Banana box", "Apple box"]

    session = client.session
    session["sorting"] = "name"
    session.save()
    assert found(client, "box") == ["Apple box", "Banana box", "Cherry box"]


def test_the_results_come_ten_per_page(client):
    for i in range(12):
        product(f"Box {i:02d}")

    assert len(found(client, "box")) == 10
    assert len(found(client, "box", start=2)) == 2
    assert len(found(client, "box", start=99)) == 2


def test_an_empty_query_finds_nothing(client):
    product("Box")

    response = client.get(reverse("lfs_search"), {"q": ""})

    assert response.context["total"] == 0
    assert "products" not in response.context


def test_livesearch_shows_the_first_five_and_the_total(client):
    for i in range(7):
        product(f"Box {i}")
    product("Lamp")

    data = json.loads(client.get(reverse("lfs_livesearch"), {"q": "box"}).content)

    assert data["state"] == "success"
    assert data["products"].count("Box ") == 5
    assert "7" in data["products"] and "Lamp" not in data["products"]


def test_livesearch_without_query_fails(client):
    assert json.loads(client.get(reverse("lfs_livesearch"), {"q": ""}).content) == {"state": "failure"}
