"""The dashboard's tile of back-in-stock notifications, tested through a real request as a shop manager: how many
confirmed notifications wait, for which products the most, and the link to their list."""

import pytest
from django.urls import reverse
from django.utils import timezone

from lfs.catalog.models import BackInStockSubscription, Product
from lfs.catalog.settings import PRODUCT_WITH_VARIANTS, VARIANT
from lfs.manage.dashboard.tiles import switch_tiles

pytestmark = pytest.mark.django_db

KEY = "back-in-stock"


@pytest.fixture
def dashboard(manager, admin_user):
    """The manager's dashboard with the tile switched on."""
    switch_tiles(admin_user, [KEY])
    return lambda: manager.get(reverse("lfs_manage_dashboard"))


def data(response) -> dict:
    return next(item["data"] for item in response.context["tiles"] if item["tile"].key == KEY)


def section(response) -> str:
    return response.content.decode().split(f'id="{KEY}"')[1].split("</section>")[0]


def waiting(product: Product, n: int, confirmed: bool = True) -> None:
    for i in range(n):
        BackInStockSubscription.objects.create(
            product=product,
            email=f"{product.slug}{i}{'' if confirmed else '-unconfirmed'}@example.com",
            confirmed=timezone.now() if confirmed else None,
        )


def test_counts_the_confirmed_notifications_and_lists_the_5_products_waited_for_most(dashboard):
    products = {name: Product.objects.create(name=name, slug=name.lower()) for name in "ABCDEF"}
    for name, n in zip("ABCDEF", (1, 4, 2, 3, 2, 1)):
        waiting(products[name], n)
    waiting(products["F"], 5, confirmed=False)  # unconfirmed ones do not wait
    gone = Product.objects.create(name="G", slug="g")
    waiting(gone, 6)
    gone.back_in_stock_subscriptions.update(notified=timezone.now())  # notified ones wait no more

    response = dashboard()

    assert data(response)["count"] == 13
    assert [(p["name"], p["count"]) for p in data(response)["products"]] == [
        ("B", 4),
        ("D", 3),
        ("C", 2),
        ("E", 2),
        ("A", 1),
    ]
    html = section(response)
    assert f'href="{reverse("lfs_manage_product_data", kwargs={"id": products["B"].id})}"' in html
    assert f'href="{reverse("lfs_manage_back_in_stock")}"' in html


def test_names_a_variant_by_its_properties_like_the_shop(dashboard):
    shirt = Product.objects.create(name="Shirt", slug="shirt", sub_type=PRODUCT_WITH_VARIANTS)
    red = Product.objects.create(name="Red", slug="red", sub_type=VARIANT, parent=shirt, active_name=True)
    waiting(red, 1)

    assert [p["name"] for p in data(dashboard())["products"]] == ["Red"]


def test_says_so_when_nobody_waits(dashboard):
    response = dashboard()

    assert data(response) == {"count": 0, "products": []}
    assert "No customer waits for a product." in section(response)


def test_is_shown_without_customizing_the_dashboard(manager):
    response = manager.get(reverse("lfs_manage_dashboard"))

    assert KEY in [item["tile"].key for item in response.context["tiles"]]
