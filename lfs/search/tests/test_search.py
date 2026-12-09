"""The shop's search and live search: what they find (active products by their texts, a product once even if its
variants match too), in which order (by relevance unless the customer chose a sorting), page by page; accents are
ignored only on PostgreSQL (unaccent)."""

import json
import re

import pytest
from django.urls import reverse

from lfs.catalog.models import DeliveryTime, Product
from lfs.catalog.settings import PRODUCT_WITH_VARIANTS, VARIANT
from lfs.manufacturer.models import Manufacturer

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("shop")]


def product(name, **fields):
    fields.setdefault("active", True)
    fields.setdefault("price", 10)
    return Product.objects.create(name=name, slug=name.lower().replace(" ", "-"), **fields)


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


def choose_sorting(client, sorting):
    session = client.session
    session["sorting"] = sorting
    session.save()


def test_products_with_the_query_in_their_name_come_before_other_matches(client):
    product("Fence slat spruce", price=1, description="looks like larch")
    product("Larch board", price=50)
    product("Shelf", price=2, sku_manufacturer="LARCH-1")
    product("Larch beam", price=30)

    assert found(client, "larch") == ["Larch beam", "Larch board", "Fence slat spruce", "Shelf"]


def test_deliverable_products_come_before_not_deliverable_ones_within_each_group(client):
    """Out of stock counts as not deliverable only without an order time, as on the product page."""
    product("Larch slat", price=1, deliverable=False)
    product("Larch out of stock", price=2, manage_stock_amount=True, stock_amount=0)
    product(
        "Larch to order",
        price=3,
        manage_stock_amount=True,
        stock_amount=0,
        order_time=DeliveryTime.objects.create(min=1, max=2),
    )
    product("Larch board", price=50)
    product("Fence", price=4, description="larch", deliverable=False)
    product("Gate", price=40, description="larch")

    assert found(client, "larch") == [
        "Larch to order",
        "Larch board",
        "Larch slat",
        "Larch out of stock",
        "Gate",
        "Fence",
    ]


def test_the_relevance_order_continues_on_the_next_page(client, shop):
    shop.product_rows, shop.product_cols = 1, 2
    shop.save()
    product("Fence", price=1, description="larch")
    product("Larch slat", price=2, deliverable=False)
    product("Larch board", price=50)

    assert found(client, "larch") == ["Larch board", "Larch slat"]
    assert found(client, "larch", start=2) == ["Fence"]


def test_a_sorting_the_customer_chose_wins_over_relevance(client):
    product("Larch board", price=50)
    product("Fence", price=1, description="larch", deliverable=False)

    choose_sorting(client, "effective_price")

    assert found(client, "larch") == ["Fence", "Larch board"]


def test_the_search_offers_relevance_as_the_sorting_until_the_customer_chooses_one(client):
    product("Larch board")

    page = client.get(reverse("lfs_search"), {"q": "larch"}).content.decode()
    assert selected_sorting(page) == "Relevance"

    choose_sorting(client, "name")
    page = client.get(reverse("lfs_search"), {"q": "larch"}).content.decode()
    assert selected_sorting(page) == "Name ascending"
    assert '<option value="">Relevance</option>' in page


def selected_sorting(page):
    """The title of the selected option of the sorting select, or None."""
    match = re.search(r'<option value="[^"]*"\s+selected="selected">([^<]*)</option>', page)
    return match and match.group(1)


def test_the_shops_default_sorting_applies_until_the_customer_chooses_one(client, settings):
    settings.LFS_PRODUCTS_SORTING = "-name"
    for name in ("Apple box", "Cherry box", "Banana box"):
        product(name)

    assert found(client, "box") == ["Cherry box", "Banana box", "Apple box"]

    session = client.session
    session["sorting"] = "name"
    session.save()
    assert found(client, "box") == ["Apple box", "Banana box", "Cherry box"]


def test_the_results_come_page_by_page_in_the_shops_format(client, shop):
    shop.product_rows, shop.product_cols = 2, 3
    shop.save()
    for i in range(8):
        product(f"Box {i:02d}")

    assert len(found(client, "box")) == 6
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
