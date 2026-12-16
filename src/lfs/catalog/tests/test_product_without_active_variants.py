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
        """The mark of the shirt among all products the discount offers to add (inactive ones too)."""
        url = reverse("lfs_manage_discount_products", kwargs={"id": discount.id})
        html = client.get(url, {"discount_products_only_active": "0"}).content.decode()
        row = html[html.index(f'<tr data-id="{shirt.id}"') :]
        row = row[: row.index("</tr>")]
        return "active" if ">Active</span>" in row else "inactive"

    assert mark() == "inactive"
    Product.objects.filter(slug="shirt-s").update(active=True)
    assert mark() == "active"


def test_the_database_filter_for_active_products_agrees_with_is_active(shirt):
    """Lists filter by ``Product.active_q`` and mark rows by ``is_active``: both must call the same products active,
    variants included."""
    shirt_s = Product.objects.get(slug="shirt-s")
    lamp = Product.objects.create(name="Lamp", slug="lamp", active=True)
    chair = Product.objects.create(name="Chair", slug="chair", active=False)
    sofa = Product.objects.create(name="Sofa", slug="sofa", active=False, sub_type=PRODUCT_WITH_VARIANTS)
    sofa_red = Product.objects.create(name="Sofa red", slug="sofa-red", active=True, parent=sofa, sub_type=VARIANT)
    table = Product.objects.create(name="Table", slug="table", active=True, sub_type=PRODUCT_WITH_VARIANTS)
    oak = Product.objects.create(name="Table oak", slug="table-oak", active=True, parent=table, sub_type=VARIANT)
    pine = Product.objects.create(name="Table pine", slug="table-pine", active=False, parent=table, sub_type=VARIANT)
    bench = Product.objects.create(name="Bench", slug="bench", active=True)
    left_over = Product.objects.create(name="Bench oak", slug="bench-oak", active=True, parent=bench, sub_type=VARIANT)
    orphan = Product.objects.create(name="Orphan", slug="orphan", active=True)
    Product.objects.filter(pk=orphan.pk).update(sub_type=VARIANT)  # a variant whose parent is gone
    orphan.refresh_from_db()
    products = [shirt, shirt_s, lamp, chair, sofa, sofa_red, table, oak, pine, bench, left_over, orphan]

    filtered = set(Product.objects.filter(Product.active_q()))

    assert {p.name for p in products if p in filtered} == {p.name for p in products if p.is_active()}
    assert {p.name for p in filtered} == {"Lamp", "Table", "Table oak", "Bench"}
