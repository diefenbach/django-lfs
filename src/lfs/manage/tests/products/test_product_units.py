"""The unit fields of a product's tabs (price unit, quantity field unit and base price unit on the Data tab, packing
unit on the Stock tab) offer the shop's units from the Units tab of the shop settings; a product keeps a unit that is
no longer in that list."""

import re

import pytest
from django.urls import reverse

from lfs.catalog.models import Product, Unit

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def units():
    """The shop's units (the test database comes with the units seeded from its settings)."""
    Unit.objects.all().delete()
    Unit.objects.create(name="Stück", position=10)
    Unit.objects.create(name="Paket", position=20)


@pytest.fixture
def manager(client, admin_user):
    client.force_login(admin_user)
    return client


def options(html: str, name: str) -> list[tuple[str, bool]]:
    """Return the options of the select ``name`` in ``html`` as (value, selected)."""
    select = re.search(r'<select[^>]*name="%s"[^>]*>(.*?)</select>' % re.escape(name), html, re.S)
    assert select, f"no select named {name}"
    return [
        (value, "selected" in attributes)
        for attributes, value in re.findall(r'<option([^>]*value="([^"]*)"[^>]*)>', select.group(1))
    ]


def form_data(response) -> dict:
    """Return the data of the tab's form as the browser would send it, by the fields' HTML names."""
    form = response.context["form"]
    data = {}
    for name in form.fields:
        value = form[name].value()
        if value is None or value is False:
            continue
        data[form[name].html_name] = value
    return data


def data_url(product: Product) -> str:
    return reverse("lfs_manage_product_data", kwargs={"id": product.id})


@pytest.mark.parametrize("field", ["price_unit", "unit", "base_price_unit"])
def test_data_tab_offers_the_shops_units_in_their_order(manager, product, field):
    html = manager.get(data_url(product)).content.decode()

    assert [value for value, _selected in options(html, field)] == ["", "Stück", "Paket"]


def test_stock_tab_offers_the_shops_units_for_the_packing_unit(manager, product):
    html = manager.get(reverse("lfs_manage_product_stock", kwargs={"id": product.id})).content.decode()

    assert [value for value, _selected in options(html, "stock-packing_unit_unit")] == ["", "Stück", "Paket"]


def test_variant_data_tab_offers_the_shops_units_for_the_base_price_unit(manager, variant_product):
    html = manager.get(data_url(variant_product)).content.decode()

    assert [value for value, _selected in options(html, "base_price_unit")] == ["", "Stück", "Paket"]


def test_a_unit_no_longer_in_the_list_is_shown_and_kept_when_the_product_is_saved(manager, product):
    Product.objects.filter(pk=product.pk).update(price_unit="Paket(e)")
    response = manager.get(data_url(product))

    assert ("Paket(e)", True) in options(response.content.decode(), "price_unit")

    manager.post(data_url(product), form_data(response) | {"name": "Renamed"})

    product.refresh_from_db()
    assert (product.name, product.price_unit) == ("Renamed", "Paket(e)")


def test_a_packing_unit_no_longer_in_the_list_is_kept_when_the_stock_is_saved(manager, product):
    Product.objects.filter(pk=product.pk).update(packing_unit_unit="Paket(e)")
    url = reverse("lfs_manage_product_stock", kwargs={"id": product.id})

    manager.post(url, form_data(manager.get(url)) | {"stock-weight": "2"})

    product.refresh_from_db()
    assert (product.weight, product.packing_unit_unit) == (2, "Paket(e)")


def test_a_unit_that_is_not_in_the_list_is_refused(manager, product):
    response = manager.get(data_url(product))

    response = manager.post(data_url(product), form_data(response) | {"price_unit": "Fass"})

    product.refresh_from_db()
    assert response.context["form"].errors["price_unit"]
    assert product.price_unit == ""
