"""The tracker-neutral snapshots the shop pages hand to analytics add-ons (such as lfs_gtm): the viewed product, the
products of a category page and of a search result. A product with variants is tracked as the variant shown, with
the category of its parent product."""

import pytest
from django.urls import reverse

from lfs.catalog.models import Category, Product
from lfs.catalog.settings import PRODUCT_WITH_VARIANTS, VARIANT

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("shop")]


@pytest.fixture
def shirt():
    """A shirt (5.00) whose default variant "Red" has its own SKU."""
    shirt = Product.objects.create(name="Shirt", slug="shirt", sub_type=PRODUCT_WITH_VARIANTS, active=True, price=5)
    red = Product.objects.create(
        name="Red", slug="red", sub_type=VARIANT, parent=shirt, active=True, sku="SKU-RED", active_sku=True
    )
    Product.objects.filter(pk=shirt.pk).update(default_variant=red)
    return Product.objects.get(pk=shirt.pk)


def items(snapshot) -> list[tuple]:
    return [(i["sku"], i["name"], i["price"], i["quantity"]) for i in snapshot["line_items"]]


def test_the_product_page_tracks_the_shown_variant(client, shirt):
    snapshot = client.get(reverse("lfs_product", args=["shirt"])).context["product_tracking"]

    assert (snapshot["currency"], snapshot["value"]) == ("EUR", 5.0)
    assert items(snapshot) == [("SKU-RED", "Shirt", 5.0, 1)]


def test_the_category_page_tracks_its_products(client, shirt):
    spade = Product.objects.create(name="Spade", slug="spade", sku="SKU-SPADE", price=12, active=True)
    category = Category.objects.create(name="Garden", slug="garden")
    category.products.set([shirt, spade])

    snapshot = client.get(reverse("lfs_category", args=["garden"])).context["item_list_tracking"]

    assert (snapshot["list_id"], snapshot["list_name"], snapshot["value"]) == ("garden", "Garden", 17.0)
    assert sorted(items(snapshot)) == [("SKU-RED", "Shirt", 5.0, 1), ("SKU-SPADE", "Spade", 12.0, 1)]


def test_an_empty_category_tracks_nothing(client):
    Category.objects.create(name="Empty", slug="empty")

    assert client.get(reverse("lfs_category", args=["empty"])).context["item_list_tracking"] is None


def test_the_search_result_tracks_the_found_products(client, shirt):
    snapshot = client.get(reverse("lfs_search"), {"q": "Shirt"}).context["item_list_tracking"]

    assert (snapshot["list_id"], snapshot["list_name"]) == ("search", "Shirt")
    assert items(snapshot) == [("SKU-RED", "Shirt", 5.0, 1)]


def test_items_carry_the_category_of_the_product_and_variants_that_of_their_parent(client, shirt):
    Category.objects.create(name="Clothes", slug="clothes").products.set([shirt])
    Product.objects.create(name="Spade", slug="spade", price=12, active=True)

    product_page = client.get(reverse("lfs_product", args=["shirt"])).context["product_tracking"]
    category_page = client.get(reverse("lfs_category", args=["clothes"])).context["item_list_tracking"]
    search = client.get(reverse("lfs_search"), {"q": "Spade"}).context["item_list_tracking"]

    assert [i["category"] for i in product_page["line_items"] + category_page["line_items"]] == ["Clothes", "Clothes"]
    assert [i["category"] for i in search["line_items"]] == [None]
