"""The dashboard tile "Out of stock", tested through real requests as a shop manager: it lists the active products and
variants that manage their stock and have none left, each variant on its own with its options, counts them all, and
leads to the product list filtered by them."""

import pytest
from django.urls import reverse

from lfs.catalog.models import Product
from lfs.manage.products.views import PRODUCT_LIST_FILTERS

pytestmark = pytest.mark.django_db


def stocked(name: str, amount: float, **kwargs) -> Product:
    fields = {"active": True, "manage_stock_amount": True, "stock_amount": amount, **kwargs}
    return Product.objects.create(name=name, slug=name.lower().replace(" ", "-"), **fields)


def dashboard(manager):
    return manager.get(reverse("lfs_manage_dashboard"))


def out_of_stock(response) -> dict:
    [data] = [item["data"] for item in response.context["tiles"] if item["tile"].key == "out-of-stock"]
    return data


def section(response) -> str:
    return response.content.decode().split('id="out-of-stock"')[1].split("</section>")[0]


def test_lists_the_active_products_and_variants_out_of_stock_each_on_its_own(manager, sized_product):
    oversold = stocked("Oversold", -2)
    empty = stocked("Empty", 0)
    stocked("Stocked", 5)
    stocked("Unmanaged", 0, manage_stock_amount=False)
    stocked("Inactive", 0, active=False)
    _, shirts = sized_product("Shirt", {"S": 0, "M": 0, "L": 3})
    sized_product("Coat", {"S": 0}, active=False)  # its variants are not offered either

    response = dashboard(manager)

    data = out_of_stock(response)
    assert [(p["product_id"], p["name"], p["stock"]) for p in data["products"]] == [
        (oversold.pk, "Oversold", -2),
        (empty.pk, "Empty", 0),
        (shirts["S"].pk, "Shirt – Size S", 0),  # by the name the shop shows, then in the order of the variants
        (shirts["M"].pk, "Shirt – Size M", 0),
    ]
    assert data["total"] == 4
    html = section(response)
    assert '<span class="badge text-bg-danger ms-auto"' in html and ">4</span>" in html
    # Each row leads to its product or variant; a name cut off in the narrow tile shows in full as its tooltip.
    url = reverse("lfs_manage_product_data", kwargs={"id": shirts["S"].pk})
    assert f'href="{url}" title="Shirt – Size S">Shirt – Size S</a>' in html
    assert "Coat" not in html and "Inactive" not in html


def test_lists_eight_rows_and_says_how_many_there_are_in_all(manager):
    for i in range(10):
        stocked(f"Lamp {i}", 0)

    response = dashboard(manager)

    data = out_of_stock(response)
    assert (len(data["products"]), data["total"]) == (8, 10)
    html = section(response)
    assert "8 of 10" in html
    assert "Show all 10" in html


def test_the_button_leads_to_the_product_list_filtered_by_the_products_out_of_stock(manager):
    stocked("Lamp", 0)
    session = manager.session
    session[PRODUCT_LIST_FILTERS] = {"name": "Chair", "status": "inactive"}
    session.save()

    html = section(dashboard(manager))
    form = html.split("<form")[1].split("</form>")[0]
    assert f'action="{reverse("lfs_apply_product_filters_list")}"' in form
    assert "8 of" not in html  # all rows are shown
    fields = dict(
        (part.split('name="')[1].split('"')[0], part.split('value="')[1].split('"')[0])
        for part in form.split("<input")[1:]
        if 'type="hidden"' in part
    )
    response = manager.post(reverse("lfs_apply_product_filters_list"), fields)

    assert response.url == reverse("lfs_manage_products_list")
    # Only the stock filter is set: the other filters of the product list are cleared.
    assert manager.session[PRODUCT_LIST_FILTERS] == {"stock": "out"}


def test_says_so_when_no_product_is_out_of_stock(manager):
    stocked("Stocked", 5)

    html = section(dashboard(manager))

    assert "No products out of stock." in html
    assert "badge" not in html
    assert 'name="stock" value="out"' not in html  # no button to an empty list


def test_says_so_when_no_product_manages_its_stock(manager):
    stocked("Unmanaged", 0, manage_stock_amount=False)

    html = section(dashboard(manager))

    assert "No product manages its stock amount." in html
    assert 'name="stock" value="out"' not in html
