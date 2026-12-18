"""The property management, tested through real requests as a shop manager: the list and its search, adding and
saving a property (changing the type drops the stored values), the settings shown for each field type, the options of
a select property, the property groups and products that use it, and deleting."""

import re
from html.parser import HTMLParser

import pytest
from django.contrib.messages import get_messages
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from lfs.catalog.models import (
    GroupsPropertiesRelation,
    Product,
    ProductPropertyValue,
    Property,
    PropertyGroup,
    PropertyOption,
)
from lfs.catalog.settings import (
    VARIANT,
    PROPERTY_NUMBER_FIELD,
    PROPERTY_SELECT_FIELD,
    PROPERTY_TEXT_FIELD,
    PROPERTY_VALUE_TYPE_DEFAULT,
    PROPERTY_VALUE_TYPE_FILTER,
)

from lfs.manage.load_on_scroll import LIST_PAGE_SIZE

pytestmark = pytest.mark.django_db


def messages_of(response) -> list[str]:
    """Return the messages the request added for the manager."""
    return [str(m) for m in get_messages(response.wsgi_request)]


def form_data(response) -> dict:
    """Return the data of the page's form as the browser would send it."""
    form = response.context["form"]
    return {
        name: form[name].value()
        for name in form.fields
        if form[name].value() is not None and form[name].value() is not False
    }


def stored_value(prop: Property) -> ProductPropertyValue:
    """Store a value of the property for a product."""
    product = Product.objects.get_or_create(slug="lamp", defaults={"name": "Lamp"})[0]
    return ProductPropertyValue.objects.create(
        product=product, property=prop, value="red", type=PROPERTY_VALUE_TYPE_DEFAULT
    )


class TestStartAndList:
    def test_shows_the_first_global_property(self, manager):
        Property.objects.create(name="Local", local=True)
        first = Property.objects.create(name="Colour")

        assert manager.get(reverse("lfs_manage_properties"))["Location"] == reverse(
            "lfs_manage_property", kwargs={"id": first.id}
        )

    def test_without_global_properties_shows_the_empty_page_that_offers_to_add_one(self, manager):
        Property.objects.create(name="Local", local=True)

        response = manager.get(reverse("lfs_manage_properties"), follow=True)

        content = response.content.decode()
        assert "<html" in content
        assert f'hx-get="{reverse("lfs_add_property")}"' in content

    def test_search_finds_by_name_or_title_and_leaves_out_local_properties(self, manager):
        colour = Property.objects.create(name="Colour", title="Farbe")
        Property.objects.create(name="Size", title="Größe")
        Property.objects.create(name="Farbe lokal", local=True)

        response = manager.get(reverse("lfs_manage_property", kwargs={"id": colour.id}), {"q": "farb"})

        assert list(response.context["properties"]) == [colour]


def sidebar_entry(response, prop: Property) -> str:
    """Return the HTML of the property's entry in the sidebar list."""
    match = re.search(rf'<a [^>]*id="sidebar-property-{prop.id}".*?</a>', response.content.decode(), re.S)
    assert match, f"{prop.name} is not in the sidebar"
    return match.group(0)


def usage(entry: str) -> str:
    """Return the numbers of groups and products an entry of the sidebar names, from the element with a tooltip."""
    match = re.search(r'<span class="lfs-property-usage" title="[^"]+">(.*?)</span>', entry, re.S)
    assert match, "the entry names no numbers of groups and products"
    return " ".join(match.group(1).split())


def product(name: str) -> Product:
    """Create a product with the given name."""
    return Product.objects.create(name=name, slug=name.lower().replace(" ", "-"))


def listed(response) -> list[str]:
    """Return the names of the properties the sidebar lists."""
    return [p.name for p in response.context["properties"]]


class TestSidebar:
    """The sidebar shows what tells properties apart and filters them by use, type and whether a group uses them."""

    def test_an_entry_shows_title_type_uses_and_numbers_of_groups_and_products(self, manager):
        size = Property.objects.create(
            name="Shoe size", title="Größe", type=PROPERTY_SELECT_FIELD, variants=True, filterable=True
        )
        sneaker = product("Sneaker")
        group_with("Shoes", size, sneaker, product("Sandal"))
        group_with("Boots", size, sneaker)

        entry = sidebar_entry(manager.get(reverse("lfs_manage_property", kwargs={"id": size.id})), size)

        assert "Shoe size" in entry
        assert "Größe" in entry
        assert ">Select<" in entry
        assert 'title="For variants"' in entry
        assert 'title="Filterable"' in entry
        assert 'title="Configurable"' not in entry
        assert 'title="Display on product"' not in entry
        # The sneaker is in both groups and counts once.
        assert usage(entry) == "2 groups · 2 products"

    def test_an_entry_counts_one_group_and_one_product_in_the_singular(self, manager):
        size = Property.objects.create(name="Size")
        group_with("Shoes", size, product("Sneaker"))

        entry = sidebar_entry(manager.get(reverse("lfs_manage_property", kwargs={"id": size.id})), size)

        assert usage(entry) == "1 group · 1 product"

    def test_an_entry_shows_the_title_only_when_it_differs_from_the_name(self, manager):
        width = Property.objects.create(name="Width", title="Width", type=PROPERTY_NUMBER_FIELD, configurable=True)

        entry = sidebar_entry(manager.get(reverse("lfs_manage_property", kwargs={"id": width.id})), width)

        assert entry.count("Width") == 1
        assert ">Number<" in entry
        assert 'title="Configurable"' in entry
        assert usage(entry) == "0 groups · 0 products"

    def test_search_by_title_finds_the_property(self, manager):
        size = Property.objects.create(name="Shoe size", title="Größe")
        other = Property.objects.create(name="Colour", title="Farbe")

        response = manager.get(reverse("lfs_manage_property", kwargs={"id": other.id}), {"q": "größ"})

        assert listed(response) == ["Shoe size"]
        assert "Shoe size" in sidebar_entry(response, size)

    @pytest.mark.parametrize(
        "show, expected",
        [
            ("", ["Colour", "Material", "Size", "Weight"]),
            ("variants", ["Size"]),
            ("filterable", ["Colour", "Weight"]),
            ("configurable", ["Material"]),
            ("display_on_product", ["Weight"]),
            ("text", ["Material"]),
            ("number", ["Weight"]),
            ("select", ["Colour", "Size"]),
            ("without_products", ["Material", "Size", "Weight"]),
            ("unused", ["Colour", "Material", "Size", "Weight"]),
            ("nonsense", ["Colour", "Material", "Size", "Weight"]),
        ],
    )
    def test_the_filter_lists_the_matching_properties(self, manager, show: str, expected: list[str]):
        colour = Property.objects.create(name="Colour", type=PROPERTY_SELECT_FIELD, filterable=True)
        size = Property.objects.create(name="Size", type=PROPERTY_SELECT_FIELD, variants=True)
        Property.objects.create(name="Material", type=PROPERTY_TEXT_FIELD, configurable=True)
        Property.objects.create(name="Weight", type=PROPERTY_NUMBER_FIELD, filterable=True, display_on_product=True)
        Property.objects.create(name="Local", local=True, filterable=True)
        group_with("Shirts", colour, product("Polo shirt"))
        # Size is in a group, but the group has no products.
        group_with("Shoes", size)

        response = manager.get(reverse("lfs_manage_property", kwargs={"id": colour.id}), {"show": show})

        assert listed(response) == expected

    def test_with_a_filter_the_open_property_stays_highlighted_and_links_keep_the_filter(self, manager):
        colour = Property.objects.create(name="Colour", filterable=True)
        volume = Property.objects.create(name="Volume", filterable=True)

        response = manager.get(
            reverse("lfs_manage_property", kwargs={"id": colour.id}), {"show": "filterable", "q": "o"}
        )

        assert "active" in sidebar_entry(response, colour).split(">")[0]
        assert "active" not in sidebar_entry(response, volume).split(">")[0]
        assert 'href="{}?q=o&amp;show=filterable"'.format(
            reverse("lfs_manage_property", kwargs={"id": volume.id})
        ) in sidebar_entry(response, volume)
        assert all(url.endswith("?q=o&show=filterable") for _, url in response.context["tabs"])
        assert '<option value="filterable" selected>' in response.content.decode()

    def test_the_number_of_queries_does_not_grow_with_the_number_of_properties(self, manager):
        def queries_for(count: int) -> int:
            Property.objects.all().delete()
            group = PropertyGroup.objects.create(name=f"Group {count}")
            group.products.add(product(f"Lamp {count}"), product(f"Table {count}"))
            properties = [Property.objects.create(name=f"P{i}", title=f"T{i}", filterable=True) for i in range(count)]
            for prop in properties:
                GroupsPropertiesRelation.objects.create(group=group, property=prop)
            url = reverse("lfs_manage_property", kwargs={"id": properties[0].id})
            with CaptureQueriesContext(connection) as queries:
                manager.get(url)
            return len(queries)

        assert queries_for(10) == queries_for(50)


class TestAdd:
    def test_creates_the_property_with_its_name_as_title_and_renumbers(self, manager):
        Property.objects.create(name="Colour", position=5)

        response = manager.post(reverse("lfs_add_property"), {"name": "Size"})

        size = Property.objects.get(name="Size")
        assert size.title == "Size"
        assert list(Property.objects.values_list("name", "position")) == [("Colour", 10), ("Size", 20)]
        assert response["Location"] == reverse("lfs_manage_property", kwargs={"id": size.id})
        assert messages_of(response) == ["Property has been added."]

    def test_requires_a_name(self, manager):
        manager.post(reverse("lfs_add_property"), {"name": ""})

        assert not Property.objects.exists()


class TestSave:
    def test_a_property_needs_a_title(self, manager):
        colour = Property.objects.create(name="Colour", title="Colour")
        url = reverse("lfs_manage_property", kwargs={"id": colour.id})

        response = manager.post(url, form_data(manager.get(url)) | {"title": ""})

        assert response.context["form"].errors["title"]
        assert Property.objects.get(pk=colour.pk).title == "Colour"

    def test_saves_the_data(self, manager):
        colour = Property.objects.create(name="Colour", title="Colour", type=PROPERTY_TEXT_FIELD)
        url = reverse("lfs_manage_property", kwargs={"id": colour.id})
        data = form_data(manager.get(url)) | {"title": "Farbe", "unit": "cm", "filterable": "on"}

        response = manager.post(url, data)

        colour.refresh_from_db()
        assert (colour.title, colour.unit, colour.filterable) == ("Farbe", "cm", True)
        assert response["Location"] == url
        assert messages_of(response) == ["Property has been saved."]

    def test_saves_the_google_aspect(self, manager):
        size = Property.objects.create(name="Abmessung", title="Abmessung (B x H)")
        url = reverse("lfs_manage_property", kwargs={"id": size.id})
        page = manager.get(url)
        assert 'name="google_aspect"' in page.content.decode()

        manager.post(url, form_data(page) | {"google_aspect": "size"})

        assert Property.objects.get(pk=size.pk).google_aspect == "size"

    def test_an_unknown_google_aspect_is_refused(self, manager):
        size = Property.objects.create(name="Abmessung", title="Abmessung (B x H)", google_aspect="size")
        url = reverse("lfs_manage_property", kwargs={"id": size.id})

        response = manager.post(url, form_data(manager.get(url)) | {"google_aspect": "suggestedGender"})

        assert response.context["form"].errors["google_aspect"]
        assert Property.objects.get(pk=size.pk).google_aspect == "size"

    def test_changing_the_type_drops_the_stored_values(self, manager):
        colour = Property.objects.create(name="Colour", title="Colour", type=PROPERTY_TEXT_FIELD)
        stored_value(colour)
        url = reverse("lfs_manage_property", kwargs={"id": colour.id})

        manager.post(url, form_data(manager.get(url)) | {"type": PROPERTY_SELECT_FIELD})

        assert not ProductPropertyValue.objects.exists()

    def test_keeping_the_type_keeps_the_stored_values(self, manager):
        colour = Property.objects.create(name="Colour", title="Colour", type=PROPERTY_TEXT_FIELD)
        stored_value(colour)
        url = reverse("lfs_manage_property", kwargs={"id": colour.id})

        manager.post(url, form_data(manager.get(url)) | {"title": "Farbe"})

        assert ProductPropertyValue.objects.count() == 1

    def test_an_invalid_type_is_refused(self, manager):
        colour = Property.objects.create(name="Colour", title="Colour", type=PROPERTY_NUMBER_FIELD)
        stored_value(colour)
        url = reverse("lfs_manage_property", kwargs={"id": colour.id})

        assert manager.post(url, form_data(manager.get(url)) | {"type": "99"}).context["form"].errors["type"]
        assert Property.objects.get(pk=colour.pk).type == PROPERTY_NUMBER_FIELD
        assert ProductPropertyValue.objects.count() == 1


def shown_blocks(prop: Property, manager) -> set[str]:
    """Return the ids of the type-specific blocks the property's page shows (rendered and not hidden)."""
    html = manager.get(reverse("lfs_manage_property", kwargs={"id": prop.id})).content.decode()
    blocks = ["select-field-options", "number-field-options", "step-options", "options-management"]
    return {
        block for block in blocks if (tag := re.search(rf'<div id="{block}"[^>]*>', html)) and " hidden" not in tag[0]
    }


class DivBalance(HTMLParser):
    """Counts the divs a page opens and closes."""

    def __init__(self) -> None:
        super().__init__()
        self.opened = self.closed = 0

    def handle_starttag(self, tag: str, attrs: list) -> None:
        self.opened += tag == "div"

    def handle_endtag(self, tag: str) -> None:
        self.closed += tag == "div"


@pytest.mark.parametrize(
    "url_name", ["lfs_manage_property", "lfs_manage_property_property_groups", "lfs_manage_property_products"]
)
def test_each_tab_closes_every_div_it_opens(manager, url_name: str):
    """A stray closing div ends the layout's containers early, and the browser moves what follows out of them."""
    colour = Property.objects.create(name="Colour", type=PROPERTY_SELECT_FIELD)
    parser = DivBalance()

    parser.feed(manager.get(reverse(url_name, kwargs={"id": colour.id})).content.decode())

    assert parser.closed == parser.opened


class TestTypeSettings:
    def test_a_select_field_shows_its_settings_and_options(self, manager):
        colour = Property.objects.create(name="Colour", type=PROPERTY_SELECT_FIELD)

        assert shown_blocks(colour, manager) == {"select-field-options", "options-management"}

    def test_a_number_field_shows_its_settings(self, manager):
        width = Property.objects.create(name="Width", type=PROPERTY_NUMBER_FIELD)

        assert shown_blocks(width, manager) == {"number-field-options"}

    def test_a_filterable_number_field_also_shows_its_steps(self, manager):
        width = Property.objects.create(name="Width", type=PROPERTY_NUMBER_FIELD, filterable=True)

        assert shown_blocks(width, manager) == {"number-field-options", "step-options"}

    def test_a_text_field_shows_no_type_settings(self, manager):
        material = Property.objects.create(name="Material", type=PROPERTY_TEXT_FIELD, filterable=True)

        assert shown_blocks(material, manager) == set()


class TestOptions:
    """The options of a select field are part of the Data tab's form: nothing changes before it is saved, and deleting
    an option, which deletes the products' values that have it, needs the confirmation."""

    @pytest.fixture
    def colour(self):
        return Property.objects.create(name="Colour", type=PROPERTY_SELECT_FIELD)

    def url(self, colour: Property) -> str:
        return reverse("lfs_manage_property", kwargs={"id": colour.id})

    def save(self, manager, colour: Property, data: dict):
        """Save the Data tab as loaded, with the options as shown, changed by ``data``."""
        response = manager.get(self.url(colour))
        options = {}
        for option in colour.options.all():
            options[f"option-{option.id}-name"] = option.name
            options[f"option-{option.id}-price"] = option.price
        return manager.post(self.url(colour), form_data(response) | {"title": "Colour"} | options | data)

    def test_the_page_shows_the_options_in_the_form_without_native_confirm(self, manager, colour):
        red = PropertyOption.objects.create(property=colour, name="Red", price=1.5)

        content = manager.get(self.url(colour)).content.decode()

        form = re.search(r'<form method="post" id="property-form".*?</form>', content, re.S)[0]
        assert f'name="option-{red.id}-name"' in form
        assert f'name="remove_option" value="{red.id}"' in form
        assert "hx-confirm" not in content

    def test_adds_options_with_their_prices_at_the_end(self, manager, colour):
        PropertyOption.objects.create(property=colour, name="Red", position=10)

        response = self.save(manager, colour, {"new_option_name": [" Green ", "Blue"], "new_option_price": ["1.5", ""]})

        assert list(colour.options.values_list("name", "price", "position")) == [
            ("Red", 0.0, 10),
            ("Green", 1.5, 20),
            ("Blue", 0.0, 30),
        ]
        assert response["Location"] == self.url(colour)
        assert messages_of(response) == ["Property has been saved."]

    def test_renames_an_option_and_changes_its_price(self, manager, colour):
        red = PropertyOption.objects.create(property=colour, name="Red", price=1)

        self.save(manager, colour, {f"option-{red.id}-name": "Dark red", f"option-{red.id}-price": "2.5"})

        red.refresh_from_db()
        assert (red.name, red.price) == ("Dark red", 2.5)

    def test_an_option_price_is_rounded_half_up_to_cents(self, manager, colour):
        """Prices round half up everywhere; a float went through Django's half-even rounding to 12.34."""
        self.save(manager, colour, {"new_option_name": "Blue", "new_option_price": "12.345"})

        assert str(colour.options.get().price) == "12.35"

    def test_deletes_an_option_with_its_values_after_the_confirmation(self, manager, colour):
        red = PropertyOption.objects.create(property=colour, name="Red", position=10)
        PropertyOption.objects.create(property=colour, name="Green", position=20)
        lamp = Product.objects.create(name="Lamp", slug="lamp")
        ProductPropertyValue.objects.create(
            product=lamp, property=colour, value=str(red.id), type=PROPERTY_VALUE_TYPE_DEFAULT
        )

        response = self.save(manager, colour, {"remove_option": red.id, "confirmed": "1"})

        assert list(colour.options.values_list("name", "position")) == [("Green", 10)]
        assert not ProductPropertyValue.objects.exists()
        assert response["Location"] == self.url(colour)

    def test_without_the_confirmation_nothing_is_deleted_or_saved(self, manager, colour):
        red = PropertyOption.objects.create(property=colour, name="Red")

        response = self.save(
            manager,
            colour,
            {"remove_option": red.id, "title": "Farbe", "new_option_name": "Blue", "new_option_price": ""},
        )

        assert list(colour.options.values_list("name", flat=True)) == ["Red"]
        assert Property.objects.get(pk=colour.pk).title == ""
        assert response.status_code == 200
        assert "Deleting options must be confirmed. Nothing has been saved." in response.content.decode()

    @pytest.mark.parametrize(
        "data",
        [
            {"new_option_name": " ", "new_option_price": "1"},
            {"new_option_name": "Blue", "new_option_price": "cheap"},
            {"new_option_name": "Blue", "new_option_price": "nan"},
            {"new_option_name": "Blue", "new_option_price": "1e20"},
            {"new_option_name": ["Blue", "Green"], "new_option_price": "1"},
            {"remove_option": "red", "confirmed": "1"},
        ],
    )
    def test_invalid_options_are_refused_and_nothing_is_saved(self, manager, colour, data: dict):
        PropertyOption.objects.create(property=colour, name="Red")

        response = self.save(manager, colour, data | {"title": "Farbe"})

        assert response.status_code == 200
        assert response.context["form"].non_field_errors()
        assert list(colour.options.values_list("name", flat=True)) == ["Red"]
        assert Property.objects.get(pk=colour.pk).title == ""

    def test_an_option_needs_a_name(self, manager, colour):
        red = PropertyOption.objects.create(property=colour, name="Red")

        response = self.save(manager, colour, {f"option-{red.id}-name": " "})

        assert "An option needs a name." in response.content.decode()
        assert PropertyOption.objects.get(pk=red.pk).name == "Red"

    def test_an_option_of_another_property_is_neither_changed_nor_deleted(self, manager, colour):
        other = PropertyOption.objects.create(property=Property.objects.create(name="Size"), name="XL")

        response = self.save(
            manager, colour, {f"option-{other.id}-name": "Hacked", "remove_option": other.id, "confirmed": "1"}
        )

        assert response.status_code == 200
        assert PropertyOption.objects.get(pk=other.pk).name == "XL"

    def test_a_rejected_save_shows_the_staged_options(self, manager, colour):
        red = PropertyOption.objects.create(property=colour, name="Red", price=1)
        green = PropertyOption.objects.create(property=colour, name="Green")

        response = self.save(
            manager,
            colour,
            {
                f"option-{red.id}-name": "Dark red",
                "remove_option": green.id,
                "new_option_name": "Blue",
                "new_option_price": "2",
            },
        )

        content = response.content.decode()
        assert re.search(rf'name="option-{red.id}-name"\s+value="Dark red"', content)
        assert re.search(rf'name="remove_option" value="{green.id}"[^>]*checked', content)
        assert re.search(r'name="new_option_name"[^>]*value="Blue"', content)
        assert list(colour.options.values_list("name", flat=True)) == ["Red", "Green"]

    def test_changing_the_type_leaves_the_options_alone(self, manager, colour):
        red = PropertyOption.objects.create(property=colour, name="Red")

        self.save(manager, colour, {"type": PROPERTY_TEXT_FIELD, f"option-{red.id}-name": "Blue"})

        assert Property.objects.get(pk=colour.pk).type == PROPERTY_TEXT_FIELD
        assert PropertyOption.objects.get(pk=red.pk).name == "Red"

    def test_options_are_not_saved_for_a_user_without_permission(self, client, django_user_model, colour):
        red = PropertyOption.objects.create(property=colour, name="Red")
        client.force_login(django_user_model.objects.create_user("customer"))

        client.post(self.url(colour), {"name": "Colour", "remove_option": red.id, "confirmed": "1"})

        assert PropertyOption.objects.filter(pk=red.pk).exists()


class TestOptionsRemoveConfirmation:
    def test_names_each_option_with_the_number_of_products_that_lose_it(self, manager):
        colour = Property.objects.create(name="Colour", type=PROPERTY_SELECT_FIELD)
        red = PropertyOption.objects.create(property=colour, name="Red")
        green = PropertyOption.objects.create(property=colour, name="Green")
        lamp = Product.objects.create(name="Lamp", slug="lamp")
        shade = Product.objects.create(name="Shade", slug="shade")
        for product, type_ in ((lamp, PROPERTY_VALUE_TYPE_DEFAULT), (lamp, PROPERTY_VALUE_TYPE_FILTER), (shade, 0)):
            ProductPropertyValue.objects.create(product=product, property=colour, value=str(red.id), type=type_)

        response = manager.get(
            reverse("lfs_manage_property_options_remove_confirm", kwargs={"id": colour.id}),
            {"option": [red.id, green.id]},
        )

        text = " ".join(re.sub(r"<[^>]+>", " ", response.content.decode()).split())
        assert "These options of “Colour” will be deleted when saving:" in text
        assert "Red – 2 products lose this option as their value" in text
        assert "Green – no products have it as their value" in text
        assert "This cannot be undone." in text
        assert 'form="property-form" name="confirmed"' in response.content.decode()


def group_with(name: str, prop: Property, *products: Product) -> PropertyGroup:
    """Create a property group that holds the property and the products."""
    group = PropertyGroup.objects.create(name=name)
    GroupsPropertiesRelation.objects.create(group=group, property=prop)
    group.products.add(*products)
    return group


def row_ids(content: str, tbody: str) -> list[int]:
    """Return the ids of the rows in the table body with the given id, in their order."""
    body = re.search(rf'<tbody id="{tbody}".*?</tbody>', content, re.S)[0]
    return [int(i) for i in re.findall(r'<tr data-id="(\d+)"', body)]


class TestPropertyGroupsTab:
    """The groups of a property are picked by drag and drop and saved with the save pill (``groups``). Removing the
    property from a group deletes the products' values for it there, so it needs the confirmation."""

    @pytest.fixture
    def colour(self):
        return Property.objects.create(name="Colour")

    def url(self, colour: Property) -> str:
        return reverse("lfs_manage_property_property_groups", kwargs={"id": colour.id})

    def test_shows_the_groups_of_the_property_and_offers_the_others_found_by_the_search(self, manager, colour):
        shirts = group_with("Shirts", colour)
        caps = group_with("Caps", colour)
        shoes = PropertyGroup.objects.create(name="Shoes")
        PropertyGroup.objects.create(name="Tables")

        content = manager.get(self.url(colour), {"filter": "sh"}).content.decode()

        assert row_ids(content, "sortable-table") == [caps.id, shirts.id]
        assert row_ids(content, "products-table") == [shoes.id]
        assert reverse("lfs_manage_property_group", kwargs={"id": caps.id}) in content

    def test_adds_the_property_at_the_end_of_each_new_group(self, manager, colour):
        shirts = PropertyGroup.objects.create(name="Shirts")
        GroupsPropertiesRelation.objects.create(
            group=shirts, property=Property.objects.create(name="Size"), position=40
        )
        caps = PropertyGroup.objects.create(name="Caps")

        response = manager.post(self.url(colour), {"groups": [shirts.id, caps.id]})

        assert GroupsPropertiesRelation.objects.get(group=shirts, property=colour).position == 50
        assert GroupsPropertiesRelation.objects.get(group=caps, property=colour).position == 10
        assert response["Location"] == self.url(colour)
        assert messages_of(response) == ["The property groups of the property have been saved."]

    def test_removing_after_the_confirmation_deletes_the_values_of_the_property_in_that_group_only(
        self, manager, colour
    ):
        lamp = Product.objects.create(name="Lamp", slug="lamp")
        size = Property.objects.create(name="Size")
        shirts = group_with("Shirts", colour, lamp)
        GroupsPropertiesRelation.objects.create(group=shirts, property=size)
        caps = group_with("Caps", colour, lamp)
        for group, prop in ((shirts, colour), (shirts, size), (caps, colour)):
            ProductPropertyValue.objects.create(
                product=lamp, property=prop, property_group=group, value="1", type=PROPERTY_VALUE_TYPE_DEFAULT
            )

        manager.post(self.url(colour), {"groups": [caps.id], "confirmed": "1"})

        assert list(colour.groups.all()) == [caps]
        assert set(ProductPropertyValue.objects.values_list("property_group", "property")) == {
            (shirts.id, size.id),
            (caps.id, colour.id),
        }

    def test_without_the_confirmation_nothing_is_removed_or_added(self, manager, colour):
        shirts = group_with("Shirts", colour)
        caps = PropertyGroup.objects.create(name="Caps")

        response = manager.post(self.url(colour), {"groups": [caps.id]})

        assert response.status_code == 400
        assert list(colour.groups.all()) == [shirts]

    @pytest.mark.parametrize("groups", [["999999"], ["shirts"], ["{caps}", "{caps}"]])
    def test_invalid_groups_are_refused_and_nothing_changes(self, manager, colour, groups: list[str]):
        caps = PropertyGroup.objects.create(name="Caps")

        response = manager.post(self.url(colour), {"groups": [g.format(caps=caps.id) for g in groups]})

        assert response.status_code == 400
        assert not colour.groups.exists()

    def test_nothing_changes_for_a_user_without_permission(self, client, django_user_model, colour):
        caps = PropertyGroup.objects.create(name="Caps")
        client.force_login(django_user_model.objects.create_user("customer"))

        client.post(self.url(colour), {"groups": [caps.id]})

        assert not colour.groups.exists()

    def test_the_confirmation_counts_the_products_that_lose_their_value_in_each_group(self, manager, colour):
        lamp = Product.objects.create(name="Lamp", slug="lamp")
        variant = Product.objects.create(name="Lamp red", slug="lamp-red", parent=lamp, sub_type=VARIANT)
        shirts = group_with("Shirts", colour, lamp)
        caps = group_with("Caps", colour)
        for product, type_ in ((lamp, PROPERTY_VALUE_TYPE_DEFAULT), (lamp, PROPERTY_VALUE_TYPE_FILTER), (variant, 0)):
            ProductPropertyValue.objects.create(
                product=product, property=colour, property_group=shirts, value="1", type=type_
            )

        response = manager.get(
            reverse("lfs_manage_property_groups_remove_confirm", kwargs={"id": colour.id}),
            {"group": [shirts.id, caps.id]},
        )

        text = " ".join(re.sub(r"<[^>]+>", " ", response.content.decode()).split())
        assert "Remove property from groups" in text
        assert "“Colour” will be removed from these groups when saving:" in text
        assert "Shirts – 2 products lose their value for “Colour”" in text
        assert "Caps – no products have a value for it" in text
        assert "This cannot be undone." in text


class TestGroupsAndProducts:
    @pytest.fixture
    def colour(self):
        return Property.objects.create(name="Colour")

    def test_lists_each_product_of_the_groups_once_with_its_groups(self, manager, colour):
        shirt = Product.objects.create(name="Shirt", slug="shirt")
        cap = Product.objects.create(name="Cap", slug="cap")
        boot = Product.objects.create(name="Boot", slug="boot")
        group_with("Summer", colour, shirt, cap)
        group_with("Basics", colour, shirt)
        group_with("Shoes", Property.objects.create(name="Size"), boot)

        response = manager.get(reverse("lfs_manage_property_products", kwargs={"id": colour.id}))

        products = response.context["products_page"].object_list
        assert [(p.name, [g.name for g in p.groups_with_property]) for p in products] == [
            ("Cap", ["Summer"]),
            ("Shirt", ["Basics", "Summer"]),
        ]
        assert reverse("lfs_manage_product_data", kwargs={"id": shirt.id}) in response.content.decode()

    def test_says_when_no_product_has_the_property(self, manager, colour):
        group_with("Summer", colour)

        response = manager.get(reverse("lfs_manage_property_products", kwargs={"id": colour.id}))

        assert "No product has this property." in response.content.decode()

    def test_pages_through_many_products(self, manager, colour):
        products = [Product.objects.create(name=f"Shirt {i:03}", slug=f"shirt-{i}") for i in range(LIST_PAGE_SIZE + 1)]
        group_with("Shirts", colour, *products)

        response = manager.get(reverse("lfs_manage_property_products", kwargs={"id": colour.id}), {"page": 2})

        assert [p.name for p in response.context["products_page"].object_list] == [f"Shirt {LIST_PAGE_SIZE:03}"]


class TestDelete:
    def test_confirmation_names_the_property(self, manager):
        colour = Property.objects.create(name="Colour")

        response = manager.get(reverse("lfs_delete_property_confirm", kwargs={"id": colour.id}))

        assert response.context["property"] == colour

    def test_deletes_the_property_with_its_options_and_values(self, manager):
        colour = Property.objects.create(name="Colour", type=PROPERTY_SELECT_FIELD)
        PropertyOption.objects.create(property=colour, name="Red")
        stored_value(colour)

        response = manager.post(reverse("lfs_delete_property", kwargs={"id": colour.id}))

        assert not Property.objects.exists()
        assert not PropertyOption.objects.exists()
        assert not ProductPropertyValue.objects.exists()
        assert response["Location"] == reverse("lfs_manage_properties")
        assert messages_of(response) == ["Property has been deleted."]


class TestBackToProduct:
    """A property opened from a product's Properties tab (``?next=<the tab's URL>``) links back to the product."""

    @pytest.fixture
    def colour(self):
        return Property.objects.create(name="Colour", title="Colour", type=PROPERTY_SELECT_FIELD)

    @pytest.fixture
    def lamp(self):
        return Product.objects.create(name="Desk Lamp", slug="desk-lamp")

    def tab_url(self, product: Product) -> str:
        return reverse("lfs_manage_product_properties", kwargs={"id": product.id})

    def test_links_back_to_the_products_properties_tab(self, manager, colour, lamp):
        url = reverse("lfs_manage_property", kwargs={"id": colour.id})

        content = manager.get(url, {"next": self.tab_url(lamp)}).content.decode()

        assert re.search(
            rf'<a[^>]*href="{self.tab_url(lamp)}"[^>]*>\s*<i[^>]*></i>\s*Back to Desk Lamp\s*</a>', content
        )

    @pytest.mark.parametrize(
        "next_url",
        [
            "https://evil.example/manage/product/{id}/properties/",
            "//evil.example/manage/product/{id}/properties/",
            "javascript:alert(1)//manage/product/{id}/properties/",
            "/manage/",
            "/manage/product/999999/properties/",
        ],
    )
    def test_a_foreign_unsafe_or_unknown_next_shows_no_link_and_is_not_kept(self, manager, colour, lamp, next_url):
        url = reverse("lfs_manage_property", kwargs={"id": colour.id})

        response = manager.get(url, {"next": next_url.format(id=lamp.id)})

        assert "Back to" not in response.content.decode()
        assert not any("next=" in tab_url for _, tab_url in response.context["tabs"])

    def test_without_next_shows_no_link_and_tabs_keep_only_search_and_filter(self, manager, colour):
        url = reverse("lfs_manage_property", kwargs={"id": colour.id})

        response = manager.get(url, {"q": "col"})

        assert "Back to" not in response.content.decode()
        assert dict(response.context["tabs"])["products"] == (
            reverse("lfs_manage_property_products", kwargs={"id": colour.id}) + "?q=col"
        )

    def test_the_tabs_keep_next_but_the_list_of_properties_does_not(self, manager, colour, lamp):
        url = reverse("lfs_manage_property", kwargs={"id": colour.id})

        response = manager.get(url, {"q": "col", "next": self.tab_url(lamp)})

        next_query = "next=" + self.tab_url(lamp).replace("/", "%2F")
        assert dict(response.context["tabs"])["products"] == (
            reverse("lfs_manage_property_products", kwargs={"id": colour.id}) + "?q=col&" + next_query
        )
        assert response.context["list_query"] == "?q=col"

    def test_the_other_tabs_also_link_back(self, manager, colour, lamp):
        url = reverse("lfs_manage_property_products", kwargs={"id": colour.id})

        assert "Back to Desk Lamp" in manager.get(url, {"next": self.tab_url(lamp)}).content.decode()

    def test_saving_the_data_keeps_next(self, manager, colour, lamp):
        url = reverse("lfs_manage_property", kwargs={"id": colour.id})
        query = "?next=" + self.tab_url(lamp).replace("/", "%2F")
        data = form_data(manager.get(url)) | {"title": "Farbe"}

        response = manager.post(url + query, data)

        assert Property.objects.get(pk=colour.pk).title == "Farbe"
        assert response["Location"] == url + query

    def test_saving_the_property_groups_keeps_next(self, manager, colour, lamp):
        caps = PropertyGroup.objects.create(name="Caps")
        url = reverse("lfs_manage_property_property_groups", kwargs={"id": colour.id})
        query = "?next=" + self.tab_url(lamp).replace("/", "%2F")
        assert f'action="{url}{query}"' in manager.get(url + query).content.decode()

        response = manager.post(url + query, {"groups": [caps.id]})

        assert list(colour.groups.all()) == [caps]
        assert response["Location"] == url + query
