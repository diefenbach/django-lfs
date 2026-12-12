"""Filtering the products of a category: which products match property, number, price and manufacturer filters, the
data of the filter portlet, the views that set and reset the filters and the sorting in the session, and what happens
to the stored property values when properties, options and property groups change."""

from types import SimpleNamespace

import pytest
from django.core.cache import cache
from django.test import Client
from django.urls import reverse

from lfs.catalog.models import (
    Category,
    GroupsPropertiesRelation,
    Product,
    ProductPropertyValue,
    ProductsPropertiesRelation,
    Property,
    PropertyGroup,
    PropertyOption,
)
from lfs.catalog.settings import (
    PRODUCT_WITH_VARIANTS,
    PROPERTY_NUMBER_FIELD,
    PROPERTY_SELECT_FIELD,
    PROPERTY_TEXT_FIELD,
    PROPERTY_VALUE_TYPE_DISPLAY,
    PROPERTY_VALUE_TYPE_FILTER,
    VARIANT,
)
from lfs.catalog.utils import (
    get_filtered_products_for_category,
    get_manufacturer_filters,
    get_price_filters,
    get_product_filters,
)
from lfs.core.signals import product_removed_property_group, property_type_changed
from lfs.manufacturer.models import Manufacturer

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("shop")]


def value(product, prop, group, value) -> ProductPropertyValue:
    return ProductPropertyValue.objects.create(
        product=product, property=prop, property_group=group, value=value, type=PROPERTY_VALUE_TYPE_FILTER
    )


@pytest.fixture
def shirts():
    """A category of shirts. Large (5, red, size S, 10 cm) and Medium (3, blue, size M, 20 cm) are in the group
    "T-Shirts"; Small (1) only has a local size S, which is not filterable."""
    acme, zeta = (
        Manufacturer.objects.create(name="Acme", slug="acme"),
        Manufacturer.objects.create(name="Zeta", slug="zeta"),
    )
    large = Product.objects.create(name="Large", slug="large", price=5, active=True, manufacturer=acme)
    medium = Product.objects.create(name="Medium", slug="medium", price=3, active=True, manufacturer=zeta)
    small = Product.objects.create(name="Small", slug="small", price=1, active=True, manufacturer=zeta)
    category = Category.objects.create(name="Shirts", slug="shirts")
    category.products.set([large, medium, small])

    group = PropertyGroup.objects.create(name="T-Shirts")
    group.products.set([large, medium])
    size = Property.objects.create(name="Size", title="Size", type=PROPERTY_TEXT_FIELD, filterable=True, position=10)
    colour = Property.objects.create(
        name="Colour", title="Colour", type=PROPERTY_SELECT_FIELD, filterable=True, position=20
    )
    length = Property.objects.create(
        name="Length", title="Length", type=PROPERTY_NUMBER_FIELD, filterable=True, position=30
    )
    for prop in (size, colour, length):
        GroupsPropertiesRelation.objects.create(group=group, property=prop)
    red = PropertyOption.objects.create(property=colour, name="Red", position=1)
    blue = PropertyOption.objects.create(property=colour, name="Blue", position=2)
    for product, (s, c, cm) in {large: ("S", red, 10), medium: ("M", blue, 20)}.items():
        value(product, size, group, s)
        value(product, colour, group, str(c.pk))
        value(product, length, group, str(cm))

    local_size = Property.objects.create(name="Size", type=PROPERTY_TEXT_FIELD, local=True, filterable=False)
    ProductsPropertiesRelation.objects.create(product=small, property=local_size, position=1)
    ProductPropertyValue.objects.create(product=small, property=local_size, value="S", type=PROPERTY_VALUE_TYPE_DISPLAY)

    return SimpleNamespace(
        category=category,
        large=large,
        medium=medium,
        small=small,
        group=group,
        size=size,
        colour=colour,
        length=length,
        red=red,
        blue=blue,
        local_size=local_size,
        acme=acme,
        zeta=zeta,
    )


def select(shirts, prop, value) -> dict:
    return {"property_id": prop.pk, "property_group_id": shirts.group.pk, "value": value}


def names(products) -> list[str]:
    return [p.name for p in products]


class TestFilteredProducts:
    def test_without_filters_all_active_products_in_the_given_order(self, shirts):
        Product.objects.create(name="Hidden", slug="hidden", price=2, active=False).categories.add(shirts.category)

        assert names(get_filtered_products_for_category(shirts.category, {}, None, "price")) == [
            "Small",
            "Medium",
            "Large",
        ]

    def test_an_unknown_sorting_from_the_session_is_ignored(self, shirts):
        assert len(get_filtered_products_for_category(shirts.category, {}, None, "no-such-field")) == 3

    def test_a_select_filter_keeps_the_products_with_one_of_the_chosen_values(self, shirts):
        def products(size):
            filters = {"select-filter": {"size": select(shirts, shirts.size, size)}}
            return names(get_filtered_products_for_category(shirts.category, filters, None, "price"))

        assert products("S") == ["Large"]
        assert products("M") == ["Medium"]
        assert products("S|M") == ["Medium", "Large"]

    def test_all_filters_must_match(self, shirts):
        def products(size, colour):
            filters = {
                "select-filter": {
                    "size": select(shirts, shirts.size, size),
                    "colour": select(shirts, shirts.colour, str(colour.pk)),
                }
            }
            return names(get_filtered_products_for_category(shirts.category, filters, None, "price"))

        assert products("S", shirts.red) == ["Large"]
        assert products("M", shirts.red) == []

    def test_a_number_filter_keeps_the_products_within_the_range(self, shirts):
        def products(low, high):
            filters = {"number-filter": {"length": select(shirts, shirts.length, (low, high))}}
            return names(get_filtered_products_for_category(shirts.category, filters, None, "price"))

        assert products(0, 9) == []
        assert products(10, 20) == ["Medium", "Large"]
        assert products(15, 30) == ["Medium"]

    def test_a_product_with_variants_matches_when_one_of_its_variants_does(self, shirts):
        parent = Product.objects.create(name="Polo", slug="polo", price=4, active=True, sub_type=PRODUCT_WITH_VARIANTS)
        shirts.category.products.add(parent)
        variant = Product.objects.create(slug="polo-xl", parent=parent, active=True, sub_type=VARIANT)
        value(variant, shirts.size, shirts.group, "XL")
        cache.clear()

        filters = {"select-filter": {"size": select(shirts, shirts.size, "XL")}}

        assert names(get_filtered_products_for_category(shirts.category, filters, None, "price")) == ["Polo"]

    def test_price_and_manufacturer_filters_narrow_the_result(self, shirts):
        price = {"min": 2, "max": 4}

        assert names(get_filtered_products_for_category(shirts.category, {}, price, "price")) == ["Medium"]
        assert names(get_filtered_products_for_category(shirts.category, {}, None, "price", [shirts.zeta.pk])) == [
            "Small",
            "Medium",
        ]

    def test_shows_the_products_of_subcategories_when_the_category_says_so(self, shirts):
        polos = Category.objects.create(name="Polos", slug="polos", parent=shirts.category)
        Product.objects.create(name="Polo", slug="polo", price=4, active=True).categories.add(polos)

        assert "Polo" in names(get_filtered_products_for_category(shirts.category, {}, None, "price"))

        Category.objects.filter(pk=shirts.category.pk).update(show_all_products=False)
        category = Category.objects.get(pk=shirts.category.pk)

        assert "Polo" not in names(get_filtered_products_for_category(category, {}, None, "price"))


class TestFilterPortlet:
    def test_the_price_filter_spans_the_prices_of_the_category(self, shirts):
        assert get_price_filters(shirts.category, {}, None, []) == {
            "show_reset": False,
            "min": "1.00",
            "max": "5.00",
            "disabled": False,
            "lower": 1,
            "upper": 5,
        }

    def test_a_set_price_filter_is_shown_with_a_reset(self, shirts):
        result = get_price_filters(shirts.category, {}, {"min": 2, "max": 4}, [])

        assert (result["show_reset"], result["min"], result["max"]) == (True, "2.00", "4.00")

    def test_a_set_price_filter_keeps_the_price_range_of_the_category(self, shirts):
        """A price slider needs the full range to widen a set price filter again."""
        result = get_price_filters(shirts.category, {}, {"min": 2, "max": 4}, [])

        assert (result["lower"], result["upper"]) == (1, 5)

    def test_the_price_range_follows_the_other_filters(self, shirts):
        result = get_price_filters(shirts.category, {}, {"min": 2, "max": 2}, [shirts.zeta.pk])

        assert (result["lower"], result["upper"]) == (1, 3)

    def test_lists_the_manufacturers_of_the_category_with_their_product_counts(self, shirts):
        unfiltered = get_manufacturer_filters(shirts.category, {}, None, [])
        result = get_manufacturer_filters(shirts.category, {}, None, [shirts.zeta.pk])

        assert unfiltered["show_reset"] is False
        assert not any(i["selected"] for i in unfiltered["items"])

        assert result["show_reset"] is True
        assert [(i["obj"].name, i["obj"].products_count, i["selected"]) for i in result["items"]] == [
            ("Acme", 1, False),
            ("Zeta", 2, True),
        ]

    def test_lists_the_values_of_the_filterable_properties_with_their_product_counts(self, shirts):
        product_filter = {"select-filter": {f"{shirts.group.pk}_{shirts.size.pk}": select(shirts, shirts.size, "S")}}

        result = get_product_filters(shirts.category, product_filter, None, None, None)

        (group,) = result["select_fields"]
        assert group["property_group"] == shirts.group
        properties = {
            p["title"]: (p["show_reset"], [(i["name"], i["quantity"], i.get("checked", False)) for i in p["items"]])
            for p in group["properties"]
        }
        assert [p["title"] for p in group["properties"]] == ["Size", "Colour"]
        # text values have no position of their own, so their order is left to the database
        assert (properties["Size"][0], sorted(properties["Size"][1])) == (True, [("M", 1, False), ("S", 1, True)])
        # counted together with the chosen size S: only Large is red, and it is not blue
        assert properties["Colour"] == (False, [("Red", 1, False), ("Blue", 0, False)])
        (numbers,) = result["number_fields"]
        assert [(i["title"], i["items"]) for i in numbers["items"]] == [("Length", {"min": "10.00", "max": "20.00"})]

    def test_values_without_matching_products_come_last(self, shirts):
        product_filter = {"select-filter": {f"{shirts.group.pk}_{shirts.size.pk}": select(shirts, shirts.size, "M")}}

        (group,) = get_product_filters(shirts.category, product_filter, None, None, None)["select_fields"]

        colour = next(p for p in group["properties"] if p["title"] == "Colour")
        assert [(i["name"], i["quantity"]) for i in colour["items"]] == [("Blue", 1), ("Red", 0)]

    def test_writes_nothing_to_the_console(self, shirts, capsys):
        product_filter = {"select-filter": {f"{shirts.group.pk}_{shirts.size.pk}": select(shirts, shirts.size, "S")}}

        get_product_filters(shirts.category, product_filter, None, None, None)

        assert capsys.readouterr().out == ""

    def test_a_category_without_properties_has_no_property_filters(self, shirts):
        empty = Category.objects.create(name="Empty", slug="empty")
        empty.products.add(Product.objects.create(name="Plain", slug="plain", price=1, active=True))

        assert get_product_filters(empty, {}, None, None, None) == {"select_fields": [], "number_fields": []}


class TestFilterViews:
    def session_filter(self, client, kind):
        return client.session.get("product-filter", {}).get(kind, {})

    def test_choosing_an_option_adds_it_and_choosing_it_again_removes_it(self, client, shirts):
        def choose(value):
            url = reverse("lfs_set_product_filter", args=["shirts", shirts.group.pk, shirts.size.pk, value])
            return client.get(url)

        key = f"{shirts.group.pk}_{shirts.size.pk}"
        response = choose("S")
        assert response["Location"] == reverse("lfs_category", args=["shirts"])
        assert self.session_filter(client, "select-filter")[key]["value"] == "S"

        choose("M")
        assert self.session_filter(client, "select-filter")[key]["value"] == "S|M"

        choose("S")
        choose("M")
        assert "product-filter" not in client.session or not self.session_filter(client, "select-filter")

    def test_a_number_filter_is_kept_as_a_range(self, client, shirts):
        response = client.post(
            reverse("lfs_set_product_number_filter"),
            {
                "category_slug": "shirts",
                "property_group_id": shirts.group.pk,
                "property_id": shirts.length.pk,
                "min": "10",
                "max": "20",
            },
        )

        key = f"{shirts.group.pk}_{shirts.length.pk}"
        assert self.session_filter(client, "number-filter")[key]["value"] == [10.0, 20.0]
        assert response["Location"] == reverse("lfs_category", args=["shirts"])

    def test_the_price_filter_is_kept_and_an_invalid_minimum_counts_as_zero(self, client, shirts):
        client.get(reverse("lfs_set_price_filter", args=["shirts"]), {"min": "abc", "max": "4"})

        assert client.session["price-filter"] == {"min": 0, "max": 4.0}

    def test_an_invalid_maximum_counts_as_zero(self, client, shirts):
        client.get(reverse("lfs_set_price_filter", args=["shirts"]), {"min": "1", "max": "abc"})

        assert client.session["price-filter"] == {"min": 1.0, "max": 0}

    def test_manufacturers_are_added_one_by_one_and_reset(self, client, shirts):
        client.get(reverse("lfs_set_manufacturer_filter", args=["shirts", shirts.acme.pk]))
        client.get(reverse("lfs_set_manufacturer_filter", args=["shirts", shirts.zeta.pk]))
        client.get(reverse("lfs_set_manufacturer_filter", args=["shirts", 999]))  # no such manufacturer
        assert client.session["manufacturer-filter"] == [shirts.acme.pk, shirts.zeta.pk]

        client.get(reverse("lfs_reset_manufacturer_filter", args=["shirts", shirts.acme.pk]))
        assert client.session["manufacturer-filter"] == [shirts.zeta.pk]

        client.get(reverse("lfs_reset_all_manufacturer_filter", args=["shirts"]))
        assert "manufacturer-filter" not in client.session

    def test_resetting_one_property_filter_keeps_the_others(self, client, shirts):
        client.get(reverse("lfs_set_product_filter", args=["shirts", shirts.group.pk, shirts.size.pk, "S"]))
        client.get(reverse("lfs_set_product_filter", args=["shirts", shirts.group.pk, shirts.colour.pk, "1"]))

        client.get(reverse("lfs_reset_product_filter", args=["shirts", shirts.group.pk, shirts.size.pk]))

        assert list(self.session_filter(client, "select-filter")) == [f"{shirts.group.pk}_{shirts.colour.pk}"]

    def test_resetting_a_number_filter(self, client, shirts):
        client.post(
            reverse("lfs_set_product_number_filter"),
            {"category_slug": "shirts", "property_group_id": shirts.group.pk, "property_id": shirts.length.pk},
        )

        client.get(reverse("lfs_reset_number_filter", args=["shirts", shirts.group.pk, shirts.length.pk]))

        assert self.session_filter(client, "number-filter") == {}

    def test_resetting_a_number_filter_that_is_not_set_goes_back_to_the_category(self, client, shirts):
        response = client.get(reverse("lfs_reset_number_filter", args=["shirts", shirts.group.pk, shirts.length.pk]))

        assert response["Location"] == reverse("lfs_category", args=["shirts"])

    def test_resetting_all_filters(self, client, shirts):
        client.get(reverse("lfs_set_product_filter", args=["shirts", shirts.group.pk, shirts.size.pk, "S"]))
        client.get(reverse("lfs_set_price_filter", args=["shirts"]), {"min": "1", "max": "2"})
        client.get(reverse("lfs_set_manufacturer_filter", args=["shirts", shirts.acme.pk]))

        response = client.get(reverse("lfs_reset_all_product_filter", args=["shirts"]))

        assert not {"product-filter", "price-filter", "manufacturer-filter"} & set(client.session.keys())
        assert response["Location"] == reverse("lfs_category", args=["shirts"])

    def test_the_sorting_is_kept_and_an_empty_one_removes_it(self, client, shirts):
        response = client.post(
            reverse("lfs_catalog_set_sorting"), {"sorting": "-effective_price"}, HTTP_REFERER="/shirts/"
        )

        assert client.session["sorting"] == "-effective_price"
        assert response["Location"] == "/shirts/"

        client.post(reverse("lfs_catalog_set_sorting"), {"sorting": ""})

        assert "sorting" not in client.session

    def test_an_unknown_sorting_is_not_kept_so_the_search_still_works(self, client, shirts):
        """Any field name used to reach ``order_by`` of the search and manufacturer pages, which then failed."""
        client.post(reverse("lfs_catalog_set_sorting"), {"sorting": "-name"})
        client.post(reverse("lfs_catalog_set_sorting"), {"sorting": "no_such_field"})

        assert client.session["sorting"] == "-name"
        assert client.get(reverse("lfs_search"), {"q": "shirt"}).status_code == 200

    def test_the_sorting_cannot_be_set_from_another_site(self, shirts):
        client = Client(enforce_csrf_checks=True)

        response = client.post(reverse("lfs_catalog_set_sorting"), {"sorting": "-name"})

        assert response.status_code == 403
        assert "sorting" not in client.session

    @pytest.mark.parametrize(
        "referer, location", [("/shirts/?page=2", "/shirts/?page=2"), ("https://evil.example/", "/"), (None, "/")]
    )
    def test_it_goes_back_only_to_a_page_of_the_shop(self, client, shirts, referer, location):
        headers = {"HTTP_REFERER": referer} if referer else {}

        response = client.post(reverse("lfs_catalog_set_sorting"), {"sorting": "name"}, **headers)

        assert response["Location"] == location


class TestStoredPropertyValues:
    def values(self, product, prop=None) -> list[str]:
        qs = ProductPropertyValue.objects.filter(product=product)
        if prop is not None:
            qs = qs.filter(property=prop)
        return sorted(qs.values_list("value", flat=True))

    def test_deleting_an_option_deletes_only_the_values_that_chose_it(self, shirts):
        shirts.red.delete()

        assert self.values(shirts.large, shirts.colour) == []
        assert self.values(shirts.medium, shirts.colour) == [str(shirts.blue.pk)]
        assert self.values(shirts.large, shirts.size) == ["S"]

    def test_deleting_a_property_group_deletes_its_values(self, shirts):
        shirts.group.delete()

        assert self.values(shirts.large) == self.values(shirts.medium) == []
        assert self.values(shirts.small) == ["S"]

    def test_removing_a_property_from_its_group_deletes_its_values(self, shirts):
        GroupsPropertiesRelation.objects.get(group=shirts.group, property=shirts.size).delete()

        assert self.values(shirts.large, shirts.size) == []
        assert self.values(shirts.large, shirts.colour) == [str(shirts.red.pk)]
        assert self.values(shirts.small) == ["S"]

    def test_removing_a_product_from_a_group_deletes_its_values_of_that_group_only(self, shirts):
        clothes = PropertyGroup.objects.create(name="Clothes")
        fabric = Property.objects.create(name="Fabric", type=PROPERTY_TEXT_FIELD)
        GroupsPropertiesRelation.objects.create(group=clothes, property=fabric)
        value(shirts.large, fabric, clothes, "Cotton")

        shirts.group.products.remove(shirts.large)
        product_removed_property_group.send(sender=shirts.group, product=shirts.large)

        assert self.values(shirts.large) == ["Cotton"]
        assert len(self.values(shirts.medium)) == 3

    def test_changing_the_type_of_a_property_deletes_its_values(self, shirts):
        property_type_changed.send(shirts.size)

        assert self.values(shirts.large, shirts.size) == self.values(shirts.medium, shirts.size) == []
        assert self.values(shirts.large, shirts.colour) == [str(shirts.red.pk)]

    def test_deleting_a_property_deletes_its_values(self, shirts):
        shirts.size.delete()

        assert self.values(shirts.large) == sorted([str(shirts.red.pk), "10"])
        assert self.values(shirts.small) == ["S"]

    def test_a_property_that_is_no_longer_filterable_loses_its_filter_values(self, shirts):
        shirts.size.filterable = False
        shirts.size.save()

        assert self.values(shirts.large, shirts.size) == []
        assert self.values(shirts.large, shirts.colour) == [str(shirts.red.pk)]

    def test_a_category_offers_the_property_groups_of_its_products(self, shirts):
        assert list(shirts.category.get_property_groups()) == [shirts.group]
