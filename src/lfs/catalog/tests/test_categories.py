"""Categories: their tree (children, parents, products of subcategories), what they inherit (formats, image), their
meta tags, and the category page (products or subcategories, pages, the session it keeps)."""

import re

import pytest
from django.urls import reverse

from lfs.catalog.models import Category, Image, Product
from lfs.catalog.settings import (
    CATEGORY_VARIANT_CHEAPEST_PRICES,
    CONFIGURABLE_PRODUCT,
    PRODUCT_WITH_VARIANTS,
    STANDARD_PRODUCT,
    VARIANT,
)
from lfs.tax.models import Tax

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("shop")]


@pytest.fixture
def tree():
    """Garden > (Tools > Spades, Plants). Spades holds Spade and Shovel, Plants holds Shovel and Rose."""
    spade = Product.objects.create(name="Spade", slug="spade", price=5, active=True)
    shovel = Product.objects.create(name="Shovel", slug="shovel", price=3, active=True)
    rose = Product.objects.create(name="Rose", slug="rose", price=1, active=True)
    garden = Category.objects.create(name="Garden", slug="garden", short_description="All for the garden")
    tools = Category.objects.create(name="Tools", slug="tools", parent=garden, position=10)
    spades = Category.objects.create(name="Spades", slug="spades", parent=tools)
    plants = Category.objects.create(name="Plants", slug="plants", parent=garden, position=20)
    spades.products.set([spade, shovel])
    plants.products.set([shovel, rose])
    return garden, tools, spades, plants


def names(objects) -> list[str]:
    return [o.name for o in objects]


def sorted_names(objects) -> list[str]:
    return sorted(names(objects))


class TestTree:
    def test_children_parents_and_all_children(self, tree):
        garden, tools, spades, plants = tree

        assert names(garden.get_children()) == ["Tools", "Plants"]
        assert names(garden.get_all_children()) == ["Tools", "Spades", "Plants"]
        assert names(spades.get_parents()) == ["Tools", "Garden"]
        assert garden.get_parents() == []

    def test_own_products_and_those_of_all_subcategories(self, tree):
        garden, tools, spades, plants = tree
        Product.objects.create(name="Hidden", slug="hidden", active=False).categories.add(spades)

        assert names(garden.get_products()) == []
        assert sorted_names(spades.get_products()) == ["Shovel", "Spade"]
        assert sorted_names(garden.get_all_products()) == ["Rose", "Shovel", "Spade"]  # each product once
        assert sorted_names(tools.get_all_products()) == ["Shovel", "Spade"]

    def test_variants_are_not_listed_as_products(self, tree):
        spades = tree[2]
        spade = Product.objects.get(name="Spade")
        Product.objects.create(name="Spade XL", slug="spade-xl", parent=spade, sub_type=VARIANT, active=True)
        spades.products.add(Product.objects.get(slug="spade-xl"))

        assert sorted_names(spades.get_products()) == ["Shovel", "Spade"]


class TestInheritance:
    def test_formats_come_from_the_shop_until_a_category_has_its_own(self, tree):
        garden, tools, spades, plants = tree
        assert garden.get_format_info() == {"category_cols": 1, "product_cols": 1, "product_rows": 10}

        garden.category_cols, garden.product_cols, garden.product_rows = 2, 3, 4
        garden.save()
        assert garden.get_format_info() == {"category_cols": 1, "product_cols": 1, "product_rows": 10}

        garden.active_formats = True
        garden.save()
        assert garden.get_format_info() == {"category_cols": 2, "product_cols": 3, "product_rows": 4}
        assert Category.objects.get(pk=spades.pk).get_format_info() == garden.get_format_info()

    def test_the_image_comes_from_the_nearest_category_that_has_one(self, tree):
        garden, tools, spades, plants = tree
        assert spades.get_image() is None

        garden.image = Image.objects.create(title="Garden image")
        tools.image = Image.objects.create(title="Tools image")

        assert (spades.get_image().title, plants.get_image().title) == ("Tools image", "Garden image")


class TestMetaTags:
    @pytest.mark.parametrize(
        "field, text, expected",
        [
            ("meta_title", "Buy <name> online", "Buy Garden online"),
            ("meta_keywords", "<name>, <short-description>", "Garden, All for the garden"),
            ("meta_description", "<short-description> at <name>", "All for the garden at Garden"),
        ],
    )
    def test_placeholders_are_filled_in(self, tree, field, text, expected):
        garden = tree[0]
        setattr(garden, field, text)

        assert getattr(garden, f"get_{field}")() == expected

    def test_the_default_title_is_the_name(self, tree):
        assert tree[0].get_meta_title() == "Garden"


NET_PRICE_CALCULATOR = "lfs.net_price.calculator.NetPriceCalculator"


class TestCategoryPage:
    @pytest.mark.parametrize("sub_type", [STANDARD_PRODUCT, CONFIGURABLE_PRODUCT])
    def test_a_price_that_excludes_tax_is_shown_without_tax(self, client, sub_type):
        """The list added the customer's tax to a net price and labelled it "exc. VAT" (#194)."""
        spade = Product.objects.create(
            name="Spade",
            slug="spade",
            price=10,
            sub_type=sub_type,
            tax=Tax.objects.create(rate=19),
            price_calculator=NET_PRICE_CALCULATOR,
            active=True,
        )
        Category.objects.create(name="Tools", slug="tools").products.add(spade)

        for page in (reverse("lfs_category", args=["tools"]), reverse("lfs_product", args=["spade"])):
            # The structured data for search engines has the gross price on purpose; the customer does not see it.
            shown = re.sub(
                r'<script type="application/ld\+json">.*?</script>', "", client.get(page).content.decode(), flags=re.S
            )

            assert "10.00 EUR*" in shown
            assert "11.90" not in shown
            assert "*exc. VAT" in shown

    def test_the_cheapest_price_that_excludes_tax_is_shown_without_tax(self, client):
        tax = Tax.objects.create(rate=19)
        shirt = Product.objects.create(
            name="Shirt",
            slug="shirt",
            price=10,
            tax=tax,
            sub_type=PRODUCT_WITH_VARIANTS,
            category_variant=CATEGORY_VARIANT_CHEAPEST_PRICES,
            price_calculator=NET_PRICE_CALCULATOR,
            active=True,
        )
        for size, price in [("s", 7), ("l", 12)]:
            Product.objects.create(
                name=size,
                slug=f"shirt-{size}",
                parent=shirt,
                sub_type=VARIANT,
                active=True,
                active_price=True,
                price=price,
            )
        Category.objects.create(name="Shirts", slug="shirts").products.add(shirt)

        response = client.get(reverse("lfs_category", args=["shirts"]))

        assert b"7.00 EUR*" in response.content
        assert b"8.33" not in response.content

    def test_shows_the_products_of_the_category(self, client, tree):
        response = client.get(reverse("lfs_category", args=["spades"]))

        assert response.context["category"] == tree[2]
        assert [[p["name"] for p in row] for row in response.context["products"]] == [["Shovel"], ["Spade"]]

    def test_a_category_template_shows_the_subcategories_instead(self, client, tree):
        Category.objects.filter(slug="garden").update(template=1)

        response = client.get(reverse("lfs_category", args=["garden"]))

        assert [names(row) for row in response.context["categories"]] == [["Tools"], ["Plants"]]

    def test_splits_the_products_into_pages(self, client, tree):
        Category.objects.filter(slug="garden").update(active_formats=True, product_rows=1, product_cols=2)

        first = client.get(reverse("lfs_category", args=["garden"]))
        second = client.get(reverse("lfs_category", args=["garden"]), {"start": 2})
        beyond = client.get(reverse("lfs_category", args=["garden"]), {"start": 9})

        further = client.get(
            reverse("lfs_category", args=["garden"]), {"start": 2}, headers={"X-LFS-Product-List": "1"}
        )

        assert [[p["name"] for p in row] for row in first.context["products"]] == [["Rose", "Shovel"]]
        # Opened by its address a page shows the pages before it; the theme's product list fetches it alone.
        assert [[p["name"] for p in row] for row in second.context["products"]] == [["Rose", "Shovel"], ["Spade"]]
        assert [[p["name"] for p in row] for row in beyond.context["products"]] == [["Rose", "Shovel"], ["Spade"]]
        assert [[p["name"] for p in row] for row in further.context["products"]] == [["Spade"]]
        assert first.context["amount_of_products"] == 3

    def test_remembers_the_category_and_forgets_the_manufacturer(self, client, tree):
        session = client.session
        session["last_manufacturer"] = 1
        session.save()

        client.get(reverse("lfs_category", args=["spades"]))

        assert client.session["last_category"] == tree[2].pk
        assert "last_manufacturer" not in client.session

    def test_going_to_another_category_drops_the_filters(self, client, tree):
        client.get(reverse("lfs_category", args=["spades"]))
        client.get(reverse("lfs_set_price_filter", args=["spades"]), {"min": "1", "max": "2"})

        client.get(reverse("lfs_category", args=["spades"]))
        assert "price-filter" in client.session

        client.get(reverse("lfs_category", args=["plants"]))
        assert "price-filter" not in client.session

    def test_an_unknown_category_is_not_found(self, client, shop):
        assert client.get(reverse("lfs_category", args=["nothing"])).status_code == 404
