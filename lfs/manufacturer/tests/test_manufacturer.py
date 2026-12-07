"""The manufacturers in the shop: the list of all manufacturers page by page, a manufacturer's page with its active
products (sorted, page by page, in its format), its meta tags, and the breadcrumbs of a product visited from it."""

import pytest
from django.urls import reverse

from lfs.catalog.models import Category, Product
from lfs.catalog.settings import PRODUCT_WITH_VARIANTS, VARIANT
from lfs.manufacturer.models import Manufacturer

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("shop")]


@pytest.fixture
def acme():
    acme = Manufacturer.objects.create(name="Acme", slug="acme", short_description="Tools since 1900")
    for name, price in (("Anchor", 1), ("Bucket", 5), ("Chisel", 3)):
        Product.objects.create(name=name, slug=name.lower(), price=price, active=True, manufacturer=acme)
    Product.objects.create(name="Hidden", slug="hidden", price=2, active=False, manufacturer=acme)
    return acme


def page(client, slug="acme", **params):
    return client.get(reverse("lfs_manufacturer", kwargs={"slug": slug}), params)


def shown(response):
    """The names of the products on a manufacturer's page, in their order."""
    html = response.context["manufacturer_inline"]
    names = [p.name for p in Product.objects.all() if p.name in html]
    return sorted(names, key=html.index)


class TestList:
    def test_all_manufacturers_25_per_page(self, client):
        for i in range(27):
            Manufacturer.objects.create(name=f"Maker {i:02d}", slug=f"maker-{i}")

        first = client.get(reverse("lfs_manufacturers"))
        second = client.get(reverse("lfs_manufacturers"), {"start": 2})
        garbage = client.get(reverse("lfs_manufacturers"), {"start": "x"})

        assert len(first.context["manufacturers"]) == 25
        assert [m.name for m in second.context["manufacturers"]] == ["Maker 25", "Maker 26"]
        assert second.context["canonical_url"] == "http://testserver/manufacturers/?start=2"
        assert garbage.context["manufacturers"][0].name == "Maker 00"


class TestManufacturerPage:
    def test_shows_its_active_products_sorted_by_the_shops_default(self, client, acme, settings):
        settings.LFS_PRODUCTS_SORTING = "-effective_price"

        assert shown(page(client)) == ["Bucket", "Chisel", "Anchor"]

    def test_the_customers_sorting_wins(self, client, acme):
        session = client.session
        session["sorting"] = "name"
        session.save()

        assert shown(page(client)) == ["Anchor", "Bucket", "Chisel"]

    def test_a_product_with_variants_shows_its_default_variant(self, client, acme):
        shirt = Product.objects.create(
            name="Shirt", slug="shirt", sub_type=PRODUCT_WITH_VARIANTS, active=True, manufacturer=acme
        )
        Product.objects.create(slug="shirt-s", parent=shirt, sub_type=VARIANT, active=True)

        assert "/product/shirt-s/" in page(client).context["manufacturer_inline"]

    def test_products_come_page_by_page_in_the_manufacturers_format(self, client, acme):
        acme.active_formats = True
        acme.product_rows, acme.product_cols = 1, 2
        acme.save()

        further = client.get(
            reverse("lfs_manufacturer", kwargs={"slug": "acme"}), {"start": 2}, headers={"X-LFS-Product-List": "1"}
        )

        assert len(shown(page(client))) == 2
        # Opened by its address a page shows the pages before it; the theme's product list fetches it alone.
        assert len(shown(page(client, start=2))) == 3
        assert len(shown(page(client, start=99))) == 3
        assert len(shown(further)) == 1
        assert page(client, start=2).context["canonical_url"] == "http://testserver/manufacturer-acme/?start=2"

    def test_an_unknown_manufacturer_is_404(self, client):
        assert page(client, slug="nobody").status_code == 404

    def test_the_page_is_remembered_for_the_breadcrumbs_until_a_category_is_visited(self, client, acme):
        Category.objects.create(name="Tools", slug="tools")

        page(client)
        assert client.session["last_manufacturer"] == acme.id

        client.get(reverse("lfs_category", kwargs={"slug": "tools"}))
        assert "last_manufacturer" not in client.session

    def test_a_filter_set_in_a_category_does_not_hide_products_here(self, client, acme):
        tools = Category.objects.create(name="Tools", slug="tools")
        page(client)
        client.post(reverse("lfs_set_price_filter", kwargs={"category_slug": tools.slug}), {"min": "2", "max": "4"})

        response = page(client)

        assert response.status_code == 200
        assert sorted(shown(response)) == ["Anchor", "Bucket", "Chisel"]


@pytest.mark.parametrize(
    "field, value, expected",
    [
        ("meta_title", "<name> - Shop", "Acme - Shop"),
        ("meta_keywords", "<name>, <short-description>", "Acme, Tools since 1900"),
        ("meta_description", "<short-description>", "Tools since 1900"),
    ],
)
def test_meta_tags_replace_the_placeholders(acme, field, value, expected):
    setattr(acme, field, value)

    assert getattr(acme, "get_" + field)() == expected
