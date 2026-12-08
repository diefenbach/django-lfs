"""The property group management, tested through real requests as a shop manager: the list and its search, adding,
saving and deleting a group, picking its products and its properties in their order with the save pill (removing
drops the products' values, so it needs the confirmation), and the confirmations."""

import re

import pytest
from django.contrib.messages import get_messages
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from lfs.catalog.models import (
    Category,
    GroupsPropertiesRelation,
    Product,
    ProductPropertyValue,
    Property,
    PropertyGroup,
)
from lfs.manage.product_lists import PAGE_SIZE
from lfs.catalog.settings import PROPERTY_SELECT_FIELD, PROPERTY_TEXT_FIELD, PROPERTY_VALUE_TYPE_DEFAULT, VARIANT

pytestmark = pytest.mark.django_db


@pytest.fixture
def group():
    return PropertyGroup.objects.create(name="Lamps")


def messages_of(response) -> list[str]:
    """Return the messages the request added for the manager."""
    return [str(m) for m in get_messages(response.wsgi_request)]


def product(name: str, **kwargs) -> Product:
    return Product.objects.create(name=name, slug=name.lower().replace(" ", "-"), **kwargs)


class TestStartAndList:
    def test_shows_the_first_group_by_name(self, manager):
        PropertyGroup.objects.create(name="Tables")
        lamps = PropertyGroup.objects.create(name="Lamps")

        assert manager.get(reverse("lfs_manage_property_groups"))["Location"] == reverse(
            "lfs_manage_property_group", kwargs={"id": lamps.id}
        )

    def test_without_groups_shows_the_empty_page(self, manager):
        assert manager.get(reverse("lfs_manage_property_groups"))["Location"] == reverse(
            "lfs_manage_no_property_groups"
        )

    def test_search_filters_the_list_and_the_tabs_keep_it(self, manager, group):
        PropertyGroup.objects.create(name="Tables")

        response = manager.get(reverse("lfs_manage_property_group", kwargs={"id": group.id}), {"q": "lam"})

        assert list(response.context["property_groups"]) == [group]
        assert all(url.endswith("?q=lam") for _, url in response.context["tabs"])


def sidebar_entry(response, group: PropertyGroup) -> str:
    """Return the HTML of the group's entry in the sidebar list."""
    match = re.search(rf'<a [^>]*id="sidebar-property-group-{group.id}".*?</a>', response.content.decode(), re.S)
    assert match, f"{group.name} is not in the sidebar"
    return match.group(0)


def listed(response) -> list[str]:
    """Return the names of the groups the sidebar lists."""
    return [g.name for g in response.context["property_groups"]]


class TestSidebar:
    """The sidebar shows how many properties and products each group has and filters out the incomplete ones."""

    @pytest.fixture
    def groups(self) -> dict[str, PropertyGroup]:
        """Lamps with two properties and three products, Tables with a property only, Empty with a product only."""
        colour = Property.objects.create(name="Colour")
        size = Property.objects.create(name="Size")
        lamps = PropertyGroup.objects.create(name="Lamps")
        tables = PropertyGroup.objects.create(name="Tables")
        empty = PropertyGroup.objects.create(name="Empty")
        GroupsPropertiesRelation.objects.create(group=lamps, property=colour)
        GroupsPropertiesRelation.objects.create(group=lamps, property=size)
        GroupsPropertiesRelation.objects.create(group=tables, property=size)
        lamps.products.add(product("Lamp 1"), product("Lamp 2"), product("Lamp 3"))
        empty.products.add(product("Chair"))
        return {"lamps": lamps, "tables": tables, "empty": empty}

    def test_an_entry_shows_the_numbers_of_properties_and_products(self, manager, groups):
        response = manager.get(reverse("lfs_manage_property_group", kwargs={"id": groups["lamps"].id}))

        lamps = sidebar_entry(response, groups["lamps"])
        assert re.search(r'title="Properties"[^>]*>.*?2\s*<', lamps, re.S)
        assert re.search(r'title="Products"[^>]*>.*?3\s*<', lamps, re.S)
        tables = sidebar_entry(response, groups["tables"])
        assert re.search(r'title="Properties"[^>]*>.*?1\s*<', tables, re.S)
        assert re.search(r'title="Products"[^>]*>.*?0\s*<', tables, re.S)

    @pytest.mark.parametrize(
        "show, expected",
        [
            ("", ["Empty", "Lamps", "Tables"]),
            ("without_products", ["Tables"]),
            ("without_properties", ["Empty"]),
            ("nonsense", ["Empty", "Lamps", "Tables"]),
        ],
    )
    def test_the_filter_lists_the_matching_groups(self, manager, groups, show: str, expected: list[str]):
        response = manager.get(reverse("lfs_manage_property_group", kwargs={"id": groups["lamps"].id}), {"show": show})

        assert listed(response) == expected

    def test_with_a_filter_the_open_group_stays_highlighted_and_links_keep_the_filter(self, manager, groups):
        PropertyGroup.objects.create(name="Tents")

        response = manager.get(
            reverse("lfs_manage_property_group", kwargs={"id": groups["tables"].id}),
            {"show": "without_products", "q": "t"},
        )

        assert listed(response) == ["Tables", "Tents"]
        assert "active" in sidebar_entry(response, groups["tables"]).split(">")[0]
        tents = PropertyGroup.objects.get(name="Tents")
        assert "active" not in sidebar_entry(response, tents).split(">")[0]
        assert 'href="{}?q=t&amp;show=without_products"'.format(
            reverse("lfs_manage_property_group", kwargs={"id": tents.id})
        ) in sidebar_entry(response, tents)
        assert all(url.endswith("?q=t&show=without_products") for _, url in response.context["tabs"])
        assert '<option value="without_products" selected>' in response.content.decode()

    def test_the_number_of_queries_does_not_grow_with_the_number_of_groups(self, manager):
        def queries_for(count: int) -> int:
            PropertyGroup.objects.all().delete()
            colour = Property.objects.create(name=f"Colour {count}")
            lamp = product(f"Lamp {count}")
            groups = [PropertyGroup.objects.create(name=f"G{i}") for i in range(count)]
            for group in groups:
                GroupsPropertiesRelation.objects.create(group=group, property=colour)
                group.products.add(lamp)
            url = reverse("lfs_manage_property_group", kwargs={"id": groups[0].id})
            with CaptureQueriesContext(connection) as queries:
                manager.get(url)
            return len(queries)

        assert queries_for(10) == queries_for(50)


class TestAddSaveDelete:
    def test_adds_a_group(self, manager):
        response = manager.post(reverse("lfs_manage_add_property_group"), {"name": " Lamps "})

        lamps = PropertyGroup.objects.get()
        assert lamps.name == "Lamps"
        assert response["Location"] == reverse("lfs_manage_property_group", kwargs={"id": lamps.id})
        assert messages_of(response) == ["Property group has been created."]

    def test_a_group_needs_a_name(self, manager):
        manager.post(reverse("lfs_manage_add_property_group"), {"name": "  "})

        assert not PropertyGroup.objects.exists()

    def test_saves_the_name(self, manager, group):
        url = reverse("lfs_manage_property_group", kwargs={"id": group.id})

        response = manager.post(url, {"name": "Lights"})

        assert PropertyGroup.objects.get(pk=group.pk).name == "Lights"
        assert response["Location"] == url
        assert messages_of(response) == ["Property group has been saved."]

    def test_confirmation_names_the_group(self, manager, group):
        response = manager.get(reverse("lfs_delete_property_group_confirm", kwargs={"id": group.id}))

        assert response.context["property_group"] == group

    def test_deletes_the_group_but_not_its_products_and_properties(self, manager, group):
        group.products.add(product("Lamp"))
        GroupsPropertiesRelation.objects.create(group=group, property=Property.objects.create(name="Colour"))

        response = manager.post(reverse("lfs_delete_property_group", kwargs={"id": group.id}))

        assert not PropertyGroup.objects.exists()
        assert not GroupsPropertiesRelation.objects.exists()
        assert (Product.objects.count(), Property.objects.count()) == (1, 1)
        assert response["Location"] == reverse("lfs_manage_property_groups")


def row_ids(content: str, tbody: str) -> list[int]:
    """Return the ids of the rows in the table body with the given id, in their order."""
    body = re.search(rf'<tbody id="{tbody}".*?</tbody>', content, re.S)[0]
    return [int(i) for i in re.findall(r'<tr data-id="(\d+)"', body)]


def text_of(response) -> str:
    """Return the text of the response without tags, with single spaces."""
    return " ".join(re.sub(r"<[^>]+>", " ", response.content.decode()).split())


def value(product: Product, property: Property, group: PropertyGroup) -> ProductPropertyValue:
    return ProductPropertyValue.objects.create(
        product=product, property=property, property_group=group, value="1", type=PROPERTY_VALUE_TYPE_DEFAULT
    )


class TestProducts:
    """The products of a group are picked by drag and drop and saved with the save pill, which sends only the changes
    ("add", "remove"). Removing a product deletes its values for the group's properties, so it needs the
    confirmation."""

    def url(self, group) -> str:
        return reverse("lfs_manage_property_group_products", kwargs={"id": group.id})

    def test_shows_the_groups_products_and_offers_the_others_filtered_by_name_and_category(self, manager, group):
        lights = Category.objects.create(name="Lights", slug="lights")
        lamps = Category.objects.create(name="Lamps", slug="lamps", parent=lights)
        desk_lamp, floor_lamp, lamp_shade = product("Desk lamp"), product("Floor lamp"), product("Lamp shade")
        desk_lamp.categories.add(lamps)
        floor_lamp.categories.add(lamps)
        group.products.add(floor_lamp)

        content = manager.get(
            self.url(group),
            {
                "filter": "lamp",
                "property_group_products_category_filter": lights.id,
                "property_group_products_only_active": "0",
            },
        ).content.decode()
        uncategorized = manager.get(
            self.url(group),
            {"property_group_products_category_filter": "None", "property_group_products_only_active": "0"},
        )

        assert row_ids(content, "sortable-table") == [floor_lamp.id]
        assert row_ids(content, "products-table") == [desk_lamp.id]
        assert row_ids(uncategorized.content.decode(), "products-table") == [lamp_shade.id]

    def test_adds_the_products_sent_and_keeps_the_others(self, manager, group):
        lamp, table, chair = product("Lamp"), product("Table"), product("Chair")
        group.products.add(chair)

        response = manager.post(self.url(group), {"add": [lamp.id, table.id]})

        assert set(group.products.all()) == {lamp, table, chair}
        assert response["Location"] == self.url(group) + "?keep-filters=1"
        assert messages_of(response) == ["The products of the property group have been saved."]

    def test_removing_after_the_confirmation_drops_the_values_of_this_group_only(self, manager, group):
        lamp = product("Lamp")
        other_group = PropertyGroup.objects.create(name="Lights")
        group.products.add(lamp)
        other_group.products.add(lamp)
        colour = Property.objects.create(name="Colour")
        value(lamp, colour, group)
        value(lamp, colour, other_group)

        manager.post(self.url(group), {"remove": [lamp.id], "confirmed": "1"})

        assert not group.products.exists()
        assert list(ProductPropertyValue.objects.values_list("property_group", flat=True)) == [other_group.id]

    def test_without_the_confirmation_nothing_is_removed_or_added(self, manager, group):
        lamp, table = product("Lamp"), product("Table")
        group.products.add(lamp)
        value(lamp, Property.objects.create(name="Colour"), group)

        response = manager.post(self.url(group), {"remove": [lamp.id], "add": [table.id]})

        assert response.status_code == 400
        assert list(group.products.all()) == [lamp]
        assert ProductPropertyValue.objects.count() == 1

    @pytest.mark.parametrize(
        "data",
        [
            {"add": ["999999"]},
            {"add": ["lamp"]},
            {"add": ["{table}", "{table}"]},
            {"add": ["{table}"], "remove": ["{table}"], "confirmed": "1"},
        ],
    )
    def test_invalid_products_are_refused_and_nothing_changes(self, manager, group, data: dict):
        table = product("Table")

        response = manager.post(
            self.url(group),
            {
                key: [v.format(table=table.id) for v in values] if isinstance(values, list) else values
                for key, values in data.items()
            },
        )

        assert response.status_code == 400
        assert not group.products.exists()

    def test_nothing_changes_for_a_user_without_permission(self, client, django_user_model, group, shop):
        lamp = product("Lamp")
        client.force_login(django_user_model.objects.create_user("customer"))

        client.post(self.url(group), {"add": [lamp.id]})

        assert not group.products.exists()

    def test_the_confirmation_says_which_products_lose_their_values(self, manager, group):
        lamp, table = product("Lamp"), product("Table")
        group.products.add(lamp, table)
        value(lamp, Property.objects.create(name="Colour"), group)

        response = manager.get(
            reverse("lfs_manage_property_group_remove_confirm", kwargs={"id": group.id}),
            {"product": [lamp.id, table.id]},
        )

        text = text_of(response)
        assert "Remove products" in text
        assert "These products will be removed from “Lamps” when saving:" in text
        assert "Lamp – loses its values for the properties of this group" in text
        assert "Table – has no values for the properties of this group" in text
        assert "This cannot be undone." in text

    def test_the_confirmation_of_many_products_counts_them(self, manager, group):
        products = [product(f"Lamp {i}") for i in range(11)]
        group.products.add(*products)
        colour = Property.objects.create(name="Colour")
        for lamp in products[:4]:
            value(lamp, colour, group)

        response = manager.get(
            reverse("lfs_manage_property_group_remove_confirm", kwargs={"id": group.id}),
            {"product": [p.id for p in products]},
        )

        assert "11 products – 4 of them lose their values for the properties of this group" in text_of(response)
        assert "Lamp 0" not in text_of(response)


class TestProperties:
    """The properties of a group are an ordered list, picked and sorted by drag and drop and saved with the save pill
    ("properties", in their order). Removing a property deletes the products' values for it in this group, so it
    needs the confirmation."""

    def url(self, group) -> str:
        return reverse("lfs_manage_property_group_properties", kwargs={"id": group.id})

    @pytest.fixture
    def properties(self, group) -> list[Property]:
        """Colour, Size and Weight in the group, in this order."""
        result = [Property.objects.create(name=n) for n in ("Colour", "Size", "Weight")]
        for position, p in enumerate(result):
            GroupsPropertiesRelation.objects.create(group=group, property=p, position=(position + 1) * 10)
        return result

    def order(self, group) -> list[tuple[str, int]]:
        return list(group.groupproperties.values_list("property__name", "position"))

    def test_shows_the_groups_properties_in_their_order(self, manager, group, properties):
        colour, size, weight = properties
        GroupsPropertiesRelation.objects.filter(property=colour).update(position=99)

        content = manager.get(self.url(group)).content.decode()

        assert row_ids(content, "sortable-table") == [size.id, weight.id, colour.id]

    def test_saves_the_new_order_and_adds_a_property_where_it_was_dropped(self, manager, group, properties):
        colour, size, weight = properties
        material = Property.objects.create(name="Material")

        response = manager.post(self.url(group), {"properties": [weight.id, material.id, colour.id, size.id]})

        assert self.order(group) == [("Weight", 10), ("Material", 20), ("Colour", 30), ("Size", 40)]
        assert response["Location"] == self.url(group) + "?keep-filters=1"
        assert messages_of(response) == ["The properties of the property group have been saved."]

    def test_removing_after_the_confirmation_drops_the_values_of_the_property_in_this_group_only(
        self, manager, group, properties
    ):
        colour, size, weight = properties
        lamp = product("Lamp")
        other_group = PropertyGroup.objects.create(name="Lights")
        GroupsPropertiesRelation.objects.create(group=other_group, property=colour)
        value(lamp, colour, group)
        value(lamp, size, group)
        value(lamp, colour, other_group)

        manager.post(self.url(group), {"properties": [size.id, weight.id], "confirmed": "1"})

        assert self.order(group) == [("Size", 10), ("Weight", 20)]
        assert set(ProductPropertyValue.objects.values_list("property_group", "property")) == {
            (group.id, size.id),
            (other_group.id, colour.id),
        }

    def test_without_the_confirmation_nothing_is_removed_or_reordered(self, manager, group, properties):
        colour, size, weight = properties

        response = manager.post(self.url(group), {"properties": [weight.id, size.id]})

        assert response.status_code == 400
        assert self.order(group) == [("Colour", 10), ("Size", 20), ("Weight", 30)]

    @pytest.mark.parametrize("ids", [["999999"], ["colour"], ["{colour}", "{colour}"], ["{local}"]])
    def test_invalid_properties_are_refused_and_nothing_changes(self, manager, group, properties, ids: list[str]):
        colour = properties[0]
        local = Property.objects.create(name="Local", local=True)
        sent = [i.format(colour=colour.id, local=local.id) for i in ids] + [str(p.id) for p in properties[1:]]

        response = manager.post(self.url(group), {"properties": sent, "confirmed": "1"})

        assert response.status_code == 400
        assert self.order(group) == [("Colour", 10), ("Size", 20), ("Weight", 30)]

    def test_nothing_changes_for_a_user_without_permission(self, client, django_user_model, group, properties):
        client.force_login(django_user_model.objects.create_user("customer"))

        client.post(self.url(group), {"properties": [properties[2].id], "confirmed": "1"})

        assert self.order(group) == [("Colour", 10), ("Size", 20), ("Weight", 30)]

    def test_offers_global_properties_not_yet_in_the_group_filtered_by_name_and_type(self, manager, group):
        colour = Property.objects.create(name="Colour", type=PROPERTY_SELECT_FIELD)
        Property.objects.create(name="Colour code", type=PROPERTY_TEXT_FIELD)
        Property.objects.create(name="Colour local", type=PROPERTY_SELECT_FIELD, local=True)
        assigned = Property.objects.create(name="Colour assigned", type=PROPERTY_SELECT_FIELD)
        GroupsPropertiesRelation.objects.create(group=group, property=assigned)

        response = manager.get(self.url(group), {"filter": "colour", "properties_type_filter": PROPERTY_SELECT_FIELD})

        assert row_ids(response.content.decode(), "products-table") == [colour.id]

    def test_the_offered_properties_load_page_by_page_with_the_filters_of_the_session(self, manager, group):
        for i in range(PAGE_SIZE + 3):
            Property.objects.create(name=f"Colour {i:02}", type=PROPERTY_SELECT_FIELD)
            Property.objects.create(name=f"Code {i:02}", type=PROPERTY_TEXT_FIELD)

        content = manager.get(
            self.url(group), {"filter": "colour", "properties_type_filter": PROPERTY_SELECT_FIELD}
        ).content.decode()
        more = re.search(r'<tr hx-get="([^"]*)"', content)[1].replace("&amp;", "&")
        rest = manager.get(more).content.decode()

        assert len(row_ids(content, "products-table")) == PAGE_SIZE
        assert [Property.objects.get(pk=i).name for i in row_ids(rest, "products-table")] == [
            f"Colour {i:02}" for i in range(PAGE_SIZE, PAGE_SIZE + 3)
        ]

    @pytest.mark.parametrize("type_filter", ["number", "checkbox", "All", ""])
    def test_a_type_filter_that_is_no_type_shows_all_properties(self, manager, group, type_filter: str):
        """The filter sent names of types ("number") for a field of numbers, which ended in a server error."""
        colour = Property.objects.create(name="Colour", type=PROPERTY_SELECT_FIELD)
        code = Property.objects.create(name="Colour code", type=PROPERTY_TEXT_FIELD)

        response = manager.get(self.url(group), {"properties_type_filter": type_filter})

        assert response.status_code == 200
        assert row_ids(response.content.decode(), "products-table") == [colour.id, code.id]

    def test_the_confirmation_counts_the_products_that_lose_their_value(self, manager, group, properties):
        colour, size, weight = properties
        lamp = product("Lamp")
        variant = product("Lamp red", parent=lamp, sub_type=VARIANT)
        value(lamp, colour, group)
        value(variant, colour, group)
        value(lamp, size, PropertyGroup.objects.create(name="Lights"))

        response = manager.get(
            reverse("lfs_manage_property_group_remove_confirm", kwargs={"id": group.id}),
            {"property": [colour.id, size.id]},
        )

        text = text_of(response)
        assert "Remove properties" in text
        assert "These properties will be removed from “Lamps” when saving:" in text
        assert "Colour – 2 products lose their value for it" in text
        assert "Size – no products have a value for it" in text
        assert "This cannot be undone." in text


class TestBackToProduct:
    """A group opened from a product's Properties tab (``?next=<the tab's URL>``) links back to the product."""

    @pytest.fixture
    def lamp(self):
        return product("Desk Lamp")

    def query(self, product: Product) -> str:
        return "?next=" + reverse("lfs_manage_product_properties", kwargs={"id": product.id}).replace("/", "%2F")

    def test_links_back_to_the_products_properties_tab(self, manager, group, lamp):
        tab_url = reverse("lfs_manage_product_properties", kwargs={"id": lamp.id})

        response = manager.get(reverse("lfs_manage_property_group", kwargs={"id": group.id}), {"next": tab_url})

        assert re.search(
            rf'<a[^>]*href="{tab_url}"[^>]*>\s*<i[^>]*></i>\s*Back to Desk Lamp\s*</a>', response.content.decode()
        )
        assert dict(response.context["tabs"])["products"] == (
            reverse("lfs_manage_property_group_products", kwargs={"id": group.id}) + self.query(lamp)
        )
        assert response.context["list_query"] == ""

    @pytest.mark.parametrize(
        "next_url",
        ["https://evil.example/manage/product/{id}/properties/", "//evil.example/manage/product/{id}/properties/"],
    )
    def test_a_next_on_another_host_shows_no_link_and_is_not_kept(self, manager, group, lamp, next_url):
        response = manager.get(
            reverse("lfs_manage_property_group", kwargs={"id": group.id}), {"next": next_url.format(id=lamp.id)}
        )

        assert "Back to" not in response.content.decode()
        assert not any("next=" in tab_url for _, tab_url in response.context["tabs"])

    def test_without_next_shows_no_link(self, manager, group):
        response = manager.get(reverse("lfs_manage_property_group", kwargs={"id": group.id}))

        assert "Back to" not in response.content.decode()
        assert dict(response.context["tabs"])["products"] == reverse(
            "lfs_manage_property_group_products", kwargs={"id": group.id}
        )

    def test_saving_the_name_keeps_next(self, manager, group, lamp):
        url = reverse("lfs_manage_property_group", kwargs={"id": group.id})

        response = manager.post(url + self.query(lamp), {"name": "Lights"})

        assert PropertyGroup.objects.get(pk=group.pk).name == "Lights"
        assert response["Location"] == url + self.query(lamp)

    def test_saving_the_products_keeps_next(self, manager, group, lamp):
        url = reverse("lfs_manage_property_group_products", kwargs={"id": group.id})
        assert f'action="{url}{self.query(lamp)}"' in manager.get(url + self.query(lamp)).content.decode()

        response = manager.post(url + self.query(lamp), {"add": [lamp.id]})

        assert list(group.products.all()) == [lamp]
        assert response["Location"] == url + "?keep-filters=1&" + self.query(lamp)[1:]

    def test_saving_the_properties_keeps_next(self, manager, group, lamp):
        colour = Property.objects.create(name="Colour")
        url = reverse("lfs_manage_property_group_properties", kwargs={"id": group.id})
        assert f'action="{url}{self.query(lamp)}"' in manager.get(url + self.query(lamp)).content.decode()

        response = manager.post(url + self.query(lamp), {"properties": [colour.id]})

        assert group.groupproperties.filter(property=colour).exists()
        assert response["Location"] == url + "?keep-filters=1&" + self.query(lamp)[1:]
