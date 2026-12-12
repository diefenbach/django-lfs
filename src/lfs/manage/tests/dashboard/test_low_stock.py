"""The dashboard tile "Low stock", tested through real requests as a shop manager: it lists the products whose stock
runs low, up to a threshold each manager sets at the tile for their own dashboard."""

import pytest
from django.contrib.auth.models import User
from django.urls import reverse

from lfs.catalog.models import Product
from lfs.catalog.settings import PRODUCT_WITH_VARIANTS, VARIANT
from lfs.manage.dashboard.tiles import switch_tiles
from lfs.manage.models import DashboardSettings

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def low_stock_shown(admin_user):
    switch_tiles(admin_user, ["low-stock"])


def stocked(name: str, amount: float, **kwargs) -> Product:
    fields = {"active": True, "manage_stock_amount": True, "stock_amount": amount, **kwargs}
    return Product.objects.create(name=name, slug=name.lower().replace(" ", "-"), **fields)


def low_stock(response) -> dict:
    [data] = [item["data"] for item in response.context["tiles"] if item["tile"].key == "low-stock"]
    return data


def set_threshold(client, threshold: object):
    return client.post(reverse("lfs_manage_dashboard_low_stock"), {"threshold": threshold})


def test_lists_the_products_with_little_stock_left_least_first(manager):
    stocked("Lamp", 3)
    chair = stocked("Chair", 1)
    stocked("Desk", 5)
    stocked("Sofa", 6)  # more than the threshold
    stocked("Bed", 0)  # out of stock: the tile "Out of stock" shows it
    stocked("Rug", 2, manage_stock_amount=False)
    stocked("Vase", 2, active=False)
    shirt = stocked("Shirt", 0, sub_type=PRODUCT_WITH_VARIANTS)
    small = stocked("Shirt S", 2, sub_type=VARIANT, parent=shirt)

    response = manager.get(reverse("lfs_manage_dashboard"))

    data = low_stock(response)
    assert data["threshold"] == 5  # the default
    assert [(p["name"], p["stock"]) for p in data["products"]] == [
        ("Chair", 1),
        (small.get_name(), 2),
        ("Lamp", 3),
        ("Desk", 5),
    ]
    html = response.content.decode().split('id="low-stock"')[1].split("</section>")[0]
    assert f'href="{reverse("lfs_manage_product_data", kwargs={"id": chair.pk})}"' in html
    assert 'name="threshold" value="5"' in html


def test_a_manager_sets_the_threshold_for_their_own_dashboard(manager, admin_user):
    stocked("Lamp", 3)
    stocked("Sofa", 6)
    other = User.objects.create_superuser("other", "other@example.com", "secret")
    switch_tiles(other, ["low-stock"])

    response = set_threshold(manager, 8)

    assert response.status_code == 200
    assert 'id="low-stock"' in response.content.decode()
    assert 'name="threshold" value="8"' in response.content.decode()
    assert [p["name"] for p in response.context["data"]["products"]] == ["Lamp", "Sofa"]
    assert DashboardSettings.objects.get(user=admin_user).low_stock_threshold == 8
    assert DashboardSettings.objects.get(user=other).low_stock_threshold == 5
    assert low_stock(manager.get(reverse("lfs_manage_dashboard")))["threshold"] == 8


def test_the_threshold_survives_moving_the_tile(manager, admin_user):
    set_threshold(manager, 8)

    manager.post(reverse("lfs_manage_dashboard_move"), {"tile": "low-stock", "row": 1, "col": 0})

    assert DashboardSettings.objects.get(user=admin_user).low_stock_threshold == 8


@pytest.mark.parametrize("threshold", [0, -1, 10000, "x", ""])
def test_an_invalid_threshold_is_refused(manager, admin_user, threshold):
    response = set_threshold(manager, threshold)

    assert response.status_code == 400
    assert DashboardSettings.objects.get(user=admin_user).low_stock_threshold == 5


def test_the_threshold_cannot_be_set_without_the_tile_shown(manager, admin_user):
    DashboardSettings.objects.filter(user=admin_user).delete()  # the default dashboard, without the tile

    assert set_threshold(manager, 8).status_code == 400
    assert not DashboardSettings.objects.exists()  # and the default layout is not replaced by an empty one


def test_a_user_without_the_manage_permission_cannot_set_the_threshold(client, shop):
    customer = User.objects.create_user("customer", password="secret")
    switch_tiles(customer, ["low-stock"])
    client.force_login(customer)

    response = set_threshold(client, 8)

    assert response.status_code == 302
    assert DashboardSettings.objects.get(user=customer).low_stock_threshold == 5


def test_says_when_no_product_runs_low(manager):
    stocked("Sofa", 6)

    response = manager.get(reverse("lfs_manage_dashboard"))

    assert low_stock(response)["products"] == []
    assert "No products with a stock amount from 1 to 5." in response.content.decode()
