"""The Properties tab of a product, tested through real requests as a shop manager. The tab is one form saved at
once: property groups picked in the search come onto the page with their values (nothing is stored before saving),
removing a group is confirmed when saving, and saving stores the groups and the default, filter and displayed values
the shop preselects, filters by and shows."""

import re

import pytest
from django.contrib.messages import get_messages
from django.http import HttpResponse
from django.test import Client
from django.urls import reverse

from lfs.catalog.models import Category, Product, ProductPropertyValue, Property, PropertyGroup, PropertyOption
from lfs.catalog.settings import (
    PRODUCT_WITH_VARIANTS,
    PROPERTY_NUMBER_FIELD,
    PROPERTY_SELECT_FIELD,
    PROPERTY_TEXT_FIELD,
    PROPERTY_VALUE_TYPE_DEFAULT,
    PROPERTY_VALUE_TYPE_DISPLAY,
    PROPERTY_VALUE_TYPE_FILTER,
    PROPERTY_VALUE_TYPE_VARIANT,
    VARIANT,
)
from lfs.catalog.utils import get_filtered_products_for_category

DEFAULT, FILTER, DISPLAY = PROPERTY_VALUE_TYPE_DEFAULT, PROPERTY_VALUE_TYPE_FILTER, PROPERTY_VALUE_TYPE_DISPLAY


@pytest.fixture
def manager(client: Client, admin_user) -> Client:
    """A test client logged in as a shop manager."""
    client.force_login(admin_user)
    return client


def messages_of(response: HttpResponse) -> list[str]:
    """Return the messages the request added for the manager."""
    return [str(m) for m in get_messages(response.wsgi_request)]


def tab_url(product: Product) -> str:
    return reverse("lfs_manage_product_properties", kwargs={"id": product.id})


def save_url(product: Product) -> str:
    return reverse("lfs_update_product_properties", kwargs={"id": product.id})


def search_url(product: Product) -> str:
    return reverse("lfs_manage_product_property_group_search", kwargs={"id": product.id})


def add_url(product: Product, group_id: int) -> str:
    return reverse("lfs_manage_product_property_group_add", kwargs={"id": product.id, "group_id": group_id})


def confirm_url(product: Product) -> str:
    return reverse("lfs_manage_product_property_group_remove_confirm", kwargs={"id": product.id})


def field(value_type: int, group: PropertyGroup, prop_: Property) -> str:
    """The name of the input for the values of ``value_type`` of ``prop_`` in ``group``."""
    return f"property-{value_type}-{group.id}-{prop_.id}"


def value_fields(html: str) -> set[str]:
    """Return the names of the value inputs on the page."""
    return set(re.findall(r'name="(property-\d-\d+-\d+)"', html))


def checked_values(html: str, name: str) -> list[str]:
    """Return the values of the checked checkboxes named ``name``."""
    return re.findall(rf'name="{name}"\s+value="(\d+)"\s+checked', html)


def listed_group_ids(html: str) -> list[int]:
    """Return the ids of the groups in the list of the tab (or of a picked group's row), in their order."""
    return [int(i) for i in re.findall(r'data-assigned-property-group="(\d+)"', html)]


def offered_group_ids(html: str) -> list[int]:
    """Return the ids of the groups the search offers to add."""
    return [int(i) for i in re.findall(r'data-add-property-group="(\d+)"', html)]


def save(client: Client, product: Product, groups: list[PropertyGroup], values: dict, **extra: str) -> HttpResponse:
    """Post the tab as the browser does: the groups on the page and the values of their inputs."""
    data = {"action": "update_properties", "groups": [g.id for g in groups], **values, **extra}
    return client.post(save_url(product), data)


@pytest.fixture
def clothes(db) -> PropertyGroup:
    """A group with a property for each type and use: weight (number; displayed and filterable), colour (select;
    displayed, filterable, configurable with prices), material (text; displayed) and size (select, only for
    variants)."""
    group = PropertyGroup.objects.create(name="Clothes")
    weight = Property.objects.create(
        name="Weight", title="Weight", type=PROPERTY_NUMBER_FIELD, display_on_product=True, filterable=True, unit="g"
    )
    colour = Property.objects.create(
        name="colour",
        title="Colour",
        type=PROPERTY_SELECT_FIELD,
        display_on_product=True,
        filterable=True,
        configurable=True,
        add_price=True,
    )
    material = Property.objects.create(
        name="Material", title="Material", type=PROPERTY_TEXT_FIELD, display_on_product=True
    )
    size = Property.objects.create(name="Size", title="Size", type=PROPERTY_SELECT_FIELD, variants=True)
    for position, prop_ in enumerate([weight, colour, material, size]):
        group.properties.add(prop_, through_defaults={"position": position})
        prop_.position = position
        prop_.save()
    for position, name in enumerate(["Red", "Blue", "Green"]):
        PropertyOption.objects.create(property=colour, name=name, position=position, price=position * 5)
    return group


@pytest.fixture
def labels(db) -> PropertyGroup:
    """A second group with one displayed text property."""
    group = PropertyGroup.objects.create(name="Labels")
    care = Property.objects.create(
        name="Care", title="Care", type=PROPERTY_TEXT_FIELD, display_on_product=True, position=0
    )
    group.properties.add(care, through_defaults={"position": 0})
    return group


def prop(group: PropertyGroup, name: str) -> Property:
    return group.properties.get(name=name)


def option(prop_: Property, name: str) -> PropertyOption:
    return prop_.options.get(name=name)


class TestTab:
    def test_lists_the_assigned_groups_with_their_number_of_properties(self, manager, product, clothes):
        PropertyGroup.objects.create(name="Unassigned")
        product.property_groups.add(clothes)

        html = manager.get(tab_url(product)).content.decode()

        assert listed_group_ids(html) == [clothes.id]
        assert f'name="groups" value="{clothes.id}" checked' in html
        assert "4 properties" in html

    def test_offers_an_input_for_each_use_of_each_property(self, manager, product, clothes):
        product.property_groups.add(clothes)
        colour, weight, material = (prop(clothes, n) for n in ("colour", "Weight", "Material"))

        html = manager.get(tab_url(product)).content.decode()

        assert value_fields(html) == {
            field(DEFAULT, clothes, colour),
            field(FILTER, clothes, colour),
            field(DISPLAY, clothes, colour),
            field(FILTER, clothes, weight),
            field(DISPLAY, clothes, weight),
            field(DISPLAY, clothes, material),
        }

    def test_the_options_of_a_select_field_are_checkboxes_for_filter_and_displayed_values(
        self, manager, product, clothes
    ):
        product.property_groups.add(clothes)
        colour = prop(clothes, "colour")
        blue = option(colour, "Blue")
        ProductPropertyValue.objects.create(
            product=product, property_group=clothes, property=colour, value=str(blue.id), type=FILTER
        )

        html = manager.get(tab_url(product)).content.decode()

        assert html.count('class="form-check-input"') == 6
        assert checked_values(html, field(FILTER, clothes, colour)) == [str(blue.id)]
        assert checked_values(html, field(DISPLAY, clothes, colour)) == []
        assert 'multiple="multiple"' not in html

    def test_a_product_with_variants_lists_its_groups_but_no_values(self, manager, product, clothes):
        product.sub_type = PRODUCT_WITH_VARIANTS
        product.save()
        product.property_groups.add(clothes)

        html = manager.get(tab_url(product)).content.decode()

        assert listed_group_ids(html) == [clothes.id]
        assert value_fields(html) == set()
        assert "Enter the values of its properties for each variant, on its tab “Properties”." in html
        assert reverse("lfs_manage_product_variants", kwargs={"id": product.id}) in html

    def test_a_variant_lists_its_variant_properties_and_takes_values(self, manager, product, clothes):
        product.sub_type = PRODUCT_WITH_VARIANTS
        product.save()
        variant = Product.objects.create(name="Variant", slug="variant", parent=product, sub_type=VARIANT)
        variant.property_groups.add(clothes)
        size = prop(clothes, "Size")
        large = PropertyOption.objects.create(property=size, name="Large")
        ProductPropertyValue.objects.create(
            product=variant,
            property_group=clothes,
            property=size,
            value=str(large.id),
            type=PROPERTY_VALUE_TYPE_VARIANT,
        )

        html = manager.get(tab_url(variant)).content.decode()

        assert "Variant properties" in html
        assert "Large" in html
        assert field(DISPLAY, clothes, prop(clothes, "Material")) in value_fields(html)


class TestSearchAndPick:
    def test_search_offers_only_matching_groups_neither_assigned_nor_on_the_page(self, manager, product, clothes):
        shoes = PropertyGroup.objects.create(name="Shoes")
        shirts = PropertyGroup.objects.create(name="Shirts")
        PropertyGroup.objects.create(name="Books")
        product.property_groups.add(clothes)

        response = manager.get(search_url(product), {"q": "sh", "groups": [clothes.id, shirts.id]})

        assert offered_group_ids(response.content.decode()) == [shoes.id]

    def test_search_without_text_offers_the_first_groups_and_says_how_many_there_are(self, manager, product):
        for i in range(12):
            PropertyGroup.objects.create(name=f"Group {i:02d}")

        html = manager.get(search_url(product), {"q": ""}).content.decode()

        assert len(offered_group_ids(html)) == 10
        assert "10 of 12 shown" in html

    def test_picking_a_group_brings_its_row_and_values_but_stores_nothing(self, manager, product, clothes):
        html = manager.get(add_url(product, clothes.id)).content.decode()

        assert listed_group_ids(html) == [clothes.id]
        assert f'name="groups" value="{clothes.id}" checked' in html
        assert 'hx-swap-oob="beforeend:#property-value-sections"' in html
        assert field(DISPLAY, clothes, prop(clothes, "Material")) in value_fields(html)
        assert not product.property_groups.exists()

    def test_picking_an_assigned_or_unknown_group_is_not_found(self, manager, product, clothes):
        product.property_groups.add(clothes)

        responses = [manager.get(add_url(product, clothes.id)), manager.get(add_url(product, 999999))]

        assert [r.status_code for r in responses] == [404, 404]


class TestSave:
    def test_saves_the_displayed_filter_and_default_values_at_once(self, manager, product, clothes):
        category = Category.objects.create(name="Shirts", slug="shirts")
        product.categories.add(category)
        product.property_groups.add(clothes)
        colour, weight, material = (prop(clothes, n) for n in ("colour", "Weight", "Material"))
        red, blue, green = (option(colour, n) for n in ("Red", "Blue", "Green"))

        response = save(
            manager,
            product,
            [clothes],
            {
                field(DISPLAY, clothes, colour): [red.id, blue.id],
                field(DISPLAY, clothes, weight): "250",
                field(DISPLAY, clothes, material): "Wool",
                field(FILTER, clothes, colour): [blue.id],
                field(FILTER, clothes, weight): "7",
                field(DEFAULT, clothes, colour): green.id,
            },
        )

        assert response["Location"] == tab_url(product)
        assert messages_of(response) == ["Properties have been updated."]
        shown = sorted((p["title"], p["value"]) for p in product.get_displayed_properties())
        assert shown == [("Colour", "Red, Blue"), ("Material", "Wool"), ("Weight", "250")]
        filters = {
            "select-filter": {"c": {"property_group_id": clothes.id, "property_id": colour.id, "value": str(blue.id)}},
            "number-filter": {"w": {"property_group_id": clothes.id, "property_id": weight.id, "value": (5, 10)}},
        }
        assert product in get_filtered_products_for_category(category, filters, None, None)
        assert product.get_default_properties_price() == 10

    def test_the_tab_shows_the_saved_values(self, manager, product, clothes):
        product.property_groups.add(clothes)
        colour, material = prop(clothes, "colour"), prop(clothes, "Material")
        red, blue = option(colour, "Red"), option(colour, "Blue")

        save(
            manager,
            product,
            [clothes],
            {field(FILTER, clothes, colour): [red.id, blue.id], field(DISPLAY, clothes, material): "Wool"},
        )

        html = manager.get(tab_url(product)).content.decode()
        assert sorted(checked_values(html, field(FILTER, clothes, colour))) == sorted([str(red.id), str(blue.id)])
        assert 'value="Wool"' in html

    def test_unchecked_options_are_removed_and_values_of_other_products_and_local_properties_kept(
        self, manager, product, clothes
    ):
        product.property_groups.add(clothes)
        colour = prop(clothes, "colour")
        red, blue = option(colour, "Red"), option(colour, "Blue")
        ProductPropertyValue.objects.create(
            product=product, property_group=clothes, property=colour, value=str(red.id), type=FILTER
        )
        local = Property.objects.create(name="Local", title="Local", type=PROPERTY_TEXT_FIELD, local=True)
        ProductPropertyValue.objects.create(product=product, property=local, value="kept", type=FILTER)
        other = Product.objects.create(name="Other", slug="other")
        ProductPropertyValue.objects.create(
            product=other, property_group=clothes, property=colour, value=str(red.id), type=FILTER
        )

        save(manager, product, [clothes], {field(FILTER, clothes, colour): [blue.id]})

        stored = ProductPropertyValue.objects.filter(type=FILTER).values_list("product__slug", "value")
        assert sorted(stored) == sorted(
            [("test-product", str(blue.id)), ("test-product", "kept"), ("other", str(red.id))]
        )

    def test_adds_a_picked_group_together_with_its_values(self, manager, product, clothes):
        material = prop(clothes, "Material")

        save(manager, product, [clothes], {field(DISPLAY, clothes, material): "Wool"})

        assert list(product.property_groups.all()) == [clothes]
        assert [p["value"] for p in product.get_displayed_properties()] == ["Wool"]

    def test_values_of_a_group_not_on_the_page_are_ignored(self, manager, product, clothes, labels):
        product.property_groups.add(labels)

        save(manager, product, [labels], {field(DISPLAY, clothes, prop(clothes, "Material")): "Wool"})

        assert list(product.property_groups.all()) == [labels]
        assert not ProductPropertyValue.objects.filter(product=product).exists()

    def test_removing_a_group_without_confirmation_saves_nothing(self, manager, product, clothes, labels):
        product.property_groups.add(clothes, labels)
        material, care = prop(clothes, "Material"), prop(labels, "Care")
        ProductPropertyValue.objects.create(
            product=product, property_group=clothes, property=material, value="Wool", type=DISPLAY
        )

        response = save(manager, product, [labels], {field(DISPLAY, labels, care): "Hand wash"})

        assert set(product.property_groups.all()) == {clothes, labels}
        assert list(ProductPropertyValue.objects.filter(product=product).values_list("value", flat=True)) == ["Wool"]
        assert messages_of(response) == ["Removing a property group must be confirmed. Nothing has been saved."]

    def test_removing_a_group_confirmed_deletes_only_its_values_of_this_product(
        self, manager, product, clothes, labels
    ):
        product.property_groups.add(clothes, labels)
        material, care = prop(clothes, "Material"), prop(labels, "Care")
        ProductPropertyValue.objects.create(
            product=product, property_group=clothes, property=material, value="Wool", type=DISPLAY
        )
        other = Product.objects.create(name="Other", slug="other")
        other.property_groups.add(clothes)
        ProductPropertyValue.objects.create(
            product=other, property_group=clothes, property=material, value="Silk", type=DISPLAY
        )

        save(manager, product, [labels], {field(DISPLAY, labels, care): "Hand wash"}, confirmed="1")

        assert list(product.property_groups.all()) == [labels]
        assert [p["value"] for p in product.get_displayed_properties()] == ["Hand wash"]
        assert [p["value"] for p in other.get_displayed_properties()] == ["Silk"]

    def test_a_product_with_variants_saves_its_groups_but_no_values(self, manager, product, clothes):
        product.sub_type = PRODUCT_WITH_VARIANTS
        product.save()

        save(manager, product, [clothes], {field(DISPLAY, clothes, prop(clothes, "Material")): "Wool"})

        assert list(product.property_groups.all()) == [clothes]
        assert not ProductPropertyValue.objects.filter(product=product).exists()


class TestRemoveConfirmation:
    def test_names_the_groups_and_how_many_stored_values_of_this_product_each_deletes(
        self, manager, product, clothes, labels
    ):
        product.property_groups.add(clothes, labels)
        colour = prop(clothes, "colour")
        for value_type in (DISPLAY, FILTER, DEFAULT):
            ProductPropertyValue.objects.create(
                product=product, property_group=clothes, property=colour, value="1", type=value_type
            )
        other = Product.objects.create(name="Other", slug="other")
        ProductPropertyValue.objects.create(
            product=other, property_group=clothes, property=colour, value="1", type=DISPLAY
        )

        html = manager.get(confirm_url(product), {"group": [clothes.id, labels.id]}).content.decode()

        assert re.search(r"Clothes</strong> –\s+<span[^>]*>deletes 3 stored values", html)
        assert re.search(r"Labels</strong> –\s+no stored values", html)
        assert 'form="properties-form" name="confirmed" value="1"' in html

    def test_asking_deletes_nothing(self, manager, product, clothes):
        product.property_groups.add(clothes)
        ProductPropertyValue.objects.create(
            product=product, property_group=clothes, property=prop(clothes, "Material"), value="Wool", type=DISPLAY
        )

        manager.get(confirm_url(product), {"group": [clothes.id]})

        assert list(product.property_groups.all()) == [clothes]
        assert ProductPropertyValue.objects.filter(product=product).count() == 1


class TestPermission:
    def test_requires_the_manage_shop_permission(self, client, django_user_model, product, clothes):
        client.force_login(django_user_model.objects.create_user(username="visitor", password="x"))
        material = prop(clothes, "Material")
        product.property_groups.add(clothes)
        other = PropertyGroup.objects.create(name="Other")

        responses = [
            client.get(tab_url(product)),
            client.get(search_url(product), {"q": ""}),
            client.get(add_url(product, other.id)),
            client.get(confirm_url(product), {"group": [clothes.id]}),
            save(client, product, [], {field(DISPLAY, clothes, material): "Wool"}, confirmed="1"),
        ]

        assert [r.status_code for r in responses] == [403] * 5
        assert list(product.property_groups.all()) == [clothes]
        assert not ProductPropertyValue.objects.filter(product=product).exists()
