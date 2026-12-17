"""The product list filtered by stock (out of stock, or low stock up to the threshold of the user's dashboard tile),
tested through real requests as a shop manager: under each product with variants it shows the variants the filter
matches, and above the list how many products and variants (articles) are affected, counted as the dashboard's stock
tiles count them. Without a stock filter the list shows no variants."""

import pytest
from django.urls import reverse

from lfs.catalog import stock
from lfs.catalog.models import Product
from lfs.manage.dashboard.tiles import switch_tiles
from lfs.manage.load_on_scroll import LIST_PAGE_SIZE

pytestmark = pytest.mark.django_db

LIST = reverse("lfs_manage_products_list")


def stocked(name: str, amount: float, **kwargs) -> Product:
    fields = {"active": True, "manage_stock_amount": True, "stock_amount": amount, **kwargs}
    return Product.objects.create(name=name, slug=name.lower().replace(" ", "-"), **fields)


def filter_by_stock(manager, value: str) -> None:
    manager.post(reverse("lfs_apply_product_filters_list"), {"stock": value})


def rows(html: str) -> list[str]:
    """The rows of the list's table, as HTML."""
    body = html.split("<tbody>")[1].split("</tbody>")[0] if "<tbody>" in html else html
    return [row.split("</tr>")[0] for row in body.split("<tr")[1:]]


def variant_rows(html: str) -> list[str]:
    return [row for row in rows(html) if "product-variant-row" in row]


def test_out_of_stock_shows_the_variants_out_of_stock_under_their_product(manager, sized_product):
    stocked("Lamp", 0)
    stocked("Chair", 4)
    shirt, shirts = sized_product("Shirt", {"S": 0, "M": 0, "L": 3})
    sized_product("Coat", {"S": 0}, active=False)

    filter_by_stock(manager, "out")
    html = manager.get(LIST).content.decode()

    names = [row["product"].name for row in manager.get(LIST).context["products_with_data"]]
    assert sorted(names) == ["Lamp", "Shirt"]
    shirt_row = next(row for row in rows(html) if f"/product/{shirt.pk}/" in row and "product-row" in row)
    assert "2 of 3 variants" in shirt_row
    # The variants follow their product, each with its options and stock, and lead to the variant.
    assert [(row.split("</a>")[0].rsplit(">", 1)[1], row.split('<td class="py-1">')[1].split("<")[0]) for row in
            variant_rows(html)] == [("Size S", "0"), ("Size M", "0")]  # fmt: skip
    assert f'href="{reverse("lfs_manage_product_data", kwargs={"id": shirts["S"].pk})}"' in variant_rows(html)[0]
    assert html.index("2 of 3 variants") < html.index("product-variant-row")
    # Above the list: the articles (products and variants) out of stock, as the tile counts them, in the products.
    assert stock.count_out_of_stock() == 3
    assert "Out of stock: 3 articles in 2 products" in html
    assert "Coat" not in html


def test_low_stock_shows_the_variants_up_to_the_threshold_of_the_users_tile(manager, admin_user, sized_product):
    stocked("Lamp", 7)
    sized_product("Shirt", {"S": 0, "M": 6, "L": 8, "XL": 20})
    switch_tiles(admin_user, ["low-stock"])
    manager.post(reverse("lfs_manage_dashboard_low_stock"), {"threshold": 8})

    filter_by_stock(manager, "low")
    html = manager.get(LIST).content.decode()

    assert [row.split("</a>")[0].rsplit(">", 1)[1] for row in variant_rows(html)] == ["Size M", "Size L"]
    assert "2 of 4 variants" in html
    assert stock.count_low_stock(8) == 3
    assert "Low stock (up to 8): 3 articles in 2 products" in html


def test_without_a_stock_filter_the_list_shows_no_variants_and_no_summary(manager, sized_product):
    stocked("Lamp", 0)
    sized_product("Shirt", {"S": 0, "M": 3})

    html = manager.get(LIST).content.decode()

    assert variant_rows(html) == []
    assert "of 2 variants" not in html
    assert "articles in" not in html


def test_the_further_pages_loaded_on_scroll_show_the_variants_of_their_products(manager, sized_product):
    for i in range(LIST_PAGE_SIZE):
        stocked(f"Lamp {i:02}", 0)
    shirt, _ = sized_product("Shirt", {"S": 0, "M": 2})
    filter_by_stock(manager, "out")
    manager.get(reverse("lfs_manage_set_product_ordering", args=["name"]))  # Shirt comes last, on page 2

    first = manager.get(LIST).content.decode()
    second = manager.get(LIST, {"page": 2}, headers={"HX-Request": "true"}).content.decode()

    assert variant_rows(first) == []
    assert len(variant_rows(second)) == 1
    assert "1 of 2 variants" in second
    assert "articles in" not in second  # the summary stands above the list once
    assert "Out of stock: 51 articles in 51 products" in first
