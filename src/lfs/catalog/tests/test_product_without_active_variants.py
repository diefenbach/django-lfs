"""A product with variants is for sale only while at least one of its variants is active (#98): without one it is
treated like an inactive product in the shop (category pages, search, product portlets, its own page), while managers
still see it."""

import pytest
from django.contrib.auth.models import User
from django.template import Context
from django.urls import reverse

from lfs.catalog.models import Category, Product
from lfs.catalog.settings import PRODUCT_WITH_VARIANTS, VARIANT
from lfs.discounts.models import Discount
from lfs.discounts.settings import DISCOUNT_TYPE_ABSOLUTE
from lfs.marketing.models import FeaturedProduct
from lfs.manufacturer.models import Manufacturer
from lfs.portlet.models import FeaturedPortlet, ForsalePortlet, LatestPortlet

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("shop")]


@pytest.fixture
def shirt() -> Product:
    """An active product with variants, on sale and made by Acme, in the category "Shirts", featured, whose only
    variant, "Shirt S", is inactive."""
    shirt = Product.objects.create(
        name="Shirt",
        slug="shirt",
        price=10,
        sub_type=PRODUCT_WITH_VARIANTS,
        active=True,
        for_sale=True,
        for_sale_price=8,
        manufacturer=Manufacturer.objects.create(name="Acme", slug="acme"),
    )
    Product.objects.create(name="Shirt S", slug="shirt-s", parent=shirt, sub_type=VARIANT, active=False)
    Category.objects.create(name="Shirts", slug="shirts").products.add(shirt)
    FeaturedProduct.objects.create(product=shirt, position=1)
    return shirt


def shown(client) -> dict[str, bool]:
    """Where the shop shows the shirt to a visitor."""
    category = client.get(reverse("lfs_category", args=["shirts"]))
    search = client.get(reverse("lfs_search"), {"q": "Shirt"})
    request = category.wsgi_request
    portlets = [
        portlet.render(Context({"request": request}))
        for portlet in (
            LatestPortlet(title="New", limit=5),
            FeaturedPortlet(title="Featured", limit=5),
            ForsalePortlet(title="Sale", limit=5),
        )
    ]
    manufacturer = client.get(reverse("lfs_manufacturer", args=["acme"]))
    return {
        "category": any(p["name"] == "Shirt" for row in category.context["products"] for p in row),
        "search": b"/product/shirt" in search.content,
        "latest portlet": "/product/shirt" in portlets[0],
        "featured portlet": "/product/shirt" in portlets[1],
        "sale portlet": "/product/shirt" in portlets[2],
        "manufacturer page": b"/product/shirt" in manufacturer.content,
        "product page": client.get(reverse("lfs_product", args=["shirt"])).status_code == 200,
    }


def test_without_an_active_variant_the_product_is_not_shown_to_visitors(client, shirt):
    assert shown(client) == dict.fromkeys(
        [
            "category",
            "search",
            "latest portlet",
            "featured portlet",
            "sale portlet",
            "manufacturer page",
            "product page",
        ],
        False,
    )
    assert not shirt.is_active()


def test_with_an_active_variant_the_product_is_shown(client, shirt):
    Product.objects.filter(slug="shirt-s").update(active=True)

    assert set(shown(client).values()) == {True}


def test_a_superuser_still_sees_its_page(client, shirt):
    client.force_login(User.objects.create_superuser("admin", "admin@example.com", "secret"))

    assert client.get(reverse("lfs_product", args=["shirt"])).status_code == 200


def test_the_product_lists_of_the_management_mark_it_inactive_until_a_variant_is_active(client, admin_user, shirt):
    """The lists annotate whether a variant is active instead of asking per row; the mark must still be right."""
    client.force_login(admin_user)
    discount = Discount.objects.create(name="Summer", value=10.0, type=DISCOUNT_TYPE_ABSOLUTE, active=True)

    def mark() -> str:
        """The mark of the shirt among the products the discount offers to add."""
        html = client.get(reverse("lfs_manage_discount_products", kwargs={"id": discount.id})).content.decode()
        row = html[html.index(f'<tr data-id="{shirt.id}"') :]
        row = row[: row.index("</tr>")]
        return "active" if "bi-check-circle-fill" in row else "inactive"

    assert mark() == "inactive"
    Product.objects.filter(slug="shirt-s").update(active=True)
    assert mark() == "active"
