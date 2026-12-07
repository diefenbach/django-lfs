"""The product management pages, tested through real requests as a shop manager: what each tab stores, which
products it lists, where it redirects, and the messages the manager sees."""

import importlib.util
import re
from urllib.parse import parse_qs, urlparse

import pytest
from django.contrib.messages import get_messages
from django.http import HttpResponse
from django.test import Client
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from lfs.catalog.models import (
    Category,
    Image,
    Product,
    ProductAccessories,
    ProductAttachment,
    ProductPropertyValue,
    ProductsPropertiesRelation,
    Property,
    PropertyGroup,
    PropertyOption,
    StaticBlock,
)
from lfs.catalog.settings import (
    CONFIGURABLE_PRODUCT,
    PRODUCT_TYPE_LOOKUP,
    PRODUCT_WITH_VARIANTS,
    PROPERTY_SELECT_FIELD,
    PROPERTY_VALUE_TYPE_DEFAULT,
    PROPERTY_VALUE_TYPE_FILTER,
    PROPERTY_VALUE_TYPE_VARIANT,
    STANDARD_PRODUCT,
    VARIANT,
)
from lfs.core.models import Shop

# The bulk prices filter uses the optional lfs_bulk_prices add-on.
requires_bulk_prices = pytest.mark.skipif(
    importlib.util.find_spec("lfs_bulk_prices") is None, reason="needs the lfs_bulk_prices add-on"
)

BULK_PRICES = "lfs_bulk_prices.calculator.BulkPricesCalculator"


@pytest.fixture
def manager(client: Client, admin_user) -> Client:
    """A test client logged in as a shop manager."""
    client.force_login(admin_user)
    return client


def messages_of(response: HttpResponse) -> list[str]:
    """Return the messages the request added for the manager."""
    return [str(m) for m in get_messages(response.wsgi_request)]


def set_session(client: Client, **values) -> None:
    """Store ``values`` in the client's session."""
    session = client.session
    session.update(values)
    session.save()


def usage_links(html: str, field: str) -> list[tuple[str, str]]:
    """Return the (href, text) pairs of the links in the help text below ``field``: the block's other users."""
    usage = re.search(rf'id="id_{field}_helptext"[^>]*>(.*?)</div>', html, re.S).group(1)
    return re.findall(r'<a href="([^"]+)">([^<]+)</a>', usage)


def tag_attrs(html: str, start: str) -> dict[str, str]:
    """Return the attributes of the first tag in ``html`` that matches the regex ``start``; bare ones map to ""."""
    tag = re.search(rf"{start}[^>]*>", html).group(0)
    return {name: value for name, value in re.findall(r'\s([\w-]+)(?:="([^"]*)")?', tag)}


def url(name: str, product: Product) -> str:
    """Return the URL of the product tab ``name``."""
    return reverse(f"lfs_manage_product_{name}", kwargs={"id": product.id})


def form_data(form) -> dict[str, object]:
    """Return the POST data a browser sends for ``form`` unchanged: unchecked checkboxes and empty values left out."""
    data = {}
    for name in form.fields:
        value = form[name].value()
        if value is None or value is False:
            continue
        data[form.add_prefix(name)] = value
    return data


def with_variant(parent_name: str = "Widget Cord", parent_sku: str = "WC-PARENT") -> tuple[Product, Product]:
    """Create a product with variants and one variant without own name and SKU."""
    parent = Product.objects.create(
        name=parent_name, slug=parent_name.lower().replace(" ", "-"), sku=parent_sku, sub_type=PRODUCT_WITH_VARIANTS
    )
    variant = Product.objects.create(
        name="", slug=f"{parent.slug}-v1", sku="", sub_type=VARIANT, parent=parent, active_name=False, active_sku=False
    )
    return parent, variant


def available_ids(response: HttpResponse) -> tuple[list[int], dict[int, list[int]]]:
    """Return the ids of the products offered on an accessories or related tab, and their variants by parent."""
    page = response.context["available_page"]
    return [p.id for p in page.object_list], {p.id: [v.id for v in p.available_variants] for p in page.object_list}


class TestProductsStartPage:
    def test_redirects_to_the_first_product_by_name(self, manager, shop):
        Product.objects.create(name="Zebra", slug="zebra")
        apple = Product.objects.create(name="Apple", slug="apple")

        response = manager.get(reverse("lfs_manage_products"))

        assert response["Location"] == url("data", apple)

    def test_redirects_to_the_no_products_page_without_products(self, manager, shop):
        response = manager.get(reverse("lfs_manage_products"))

        assert response["Location"] == reverse("lfs_manage_no_products")


class TestDataTab:
    def test_variant_gets_the_variant_form(self, manager, variant_product):
        content = manager.get(url("data", variant_product)).content.decode()

        assert 'name="active_name"' in content

    def test_standard_product_gets_the_product_form(self, manager, product):
        content = manager.get(url("data", product)).content.decode()

        assert 'name="active_name"' not in content

    @pytest.mark.parametrize("fixture", ["product", "variant_product"])
    def test_links_the_chosen_static_block_for_editing(self, manager, fixture, request):
        """Next to the select the manager opens the chosen block directly; after saving it they come back here."""
        product = request.getfixturevalue(fixture)
        guide = StaticBlock.objects.create(name="Guide", html="<p>Guide</p>")
        other = StaticBlock.objects.create(name="Other", html="<p>Other</p>")
        Product.objects.filter(pk=product.pk).update(static_block=guide)

        html = manager.get(url("data", product)).content.decode()

        back = url("data", product)
        assert f'href="{reverse("lfs_manage_static_block", kwargs={"id": guide.id})}?next={back}"' in html
        assert f'href="{reverse("lfs_manage_static_block", kwargs={"id": other.id})}' not in html

    def test_names_the_other_users_of_the_chosen_static_block(self, manager, product, variant_product, shop):
        """A change to the block shows on these pages too: categories first, then the start page, then products.

        A variant counts only when it shows its own block; otherwise it shows its parent's.
        """
        guide = StaticBlock.objects.create(name="Guide", html="<p>Guide</p>")
        other = StaticBlock.objects.create(name="Other", html="<p>Other</p>")
        lamp = Product.objects.create(name="Lamp", slug="lamp", static_block=guide)
        bulb = Product.objects.create(name="Bulb", slug="bulb", static_block=guide)
        Product.objects.create(name="Cable", slug="cable", static_block=other)
        own = Product.objects.create(
            name="Own",
            slug="own",
            sub_type=VARIANT,
            parent=product,
            active_name=True,
            active_static_block=True,
            static_block=guide,
        )
        Product.objects.filter(pk=variant_product.pk).update(static_block=guide)  # inherits the parent's block
        lights = Category.objects.create(name="Lights", slug="lights", static_block_below=guide)
        Shop.objects.filter(pk=shop.pk).update(static_block=guide)
        Product.objects.filter(pk=product.pk).update(static_block=guide)

        html = manager.get(url("data", product)).content.decode()

        assert usage_links(html, "static_block") == [
            (reverse("lfs_manage_category", kwargs={"id": lights.id}), "Lights"),
            (reverse("lfs_manage_shop_data"), "Start page"),
            (url("data", bulb), "Bulb"),
            (url("data", lamp), "Lamp"),
            (url("data", own), "Own"),
        ]

    def test_names_at_most_ten_other_users_and_counts_the_rest(self, manager, product):
        """A block on hundreds of products must not fill the page with links."""
        guide = StaticBlock.objects.create(name="Guide", html="<p>Guide</p>")
        for i in range(12):
            Product.objects.create(name=f"Lamp {i:02}", slug=f"lamp-{i}", static_block=guide)
        Product.objects.filter(pk=product.pk).update(static_block=guide)

        html = manager.get(url("data", product)).content.decode()

        assert [name for _, name in usage_links(html, "static_block")] == [f"Lamp {i:02}" for i in range(10)]
        assert "and 2 more" in html

    def test_says_nothing_when_no_one_else_uses_the_static_block(self, manager, product):
        guide = StaticBlock.objects.create(name="Guide", html="<p>Guide</p>")
        Product.objects.filter(pk=product.pk).update(static_block=guide)

        html = manager.get(url("data", product)).content.decode()

        assert 'id="id_static_block_helptext"' not in html

    def test_offers_no_edit_link_without_a_static_block(self, manager, product):
        """The pencil waits hidden and without a block to open; it opens a block only once one is saved."""
        StaticBlock.objects.create(name="Guide", html="<p>Guide</p>")

        html = manager.get(url("data", product)).content.decode()

        pencil = tag_attrs(html, r'<a [^>]*title="Edit static block"')
        assert "hidden" in pencil
        assert "href" not in pencil
        assert tag_attrs(html, r'<select [^>]*name="static_block"')["data-saved-value"] == ""

    def test_the_edit_link_opens_the_saved_static_block_and_comes_back(self, manager, product):
        guide = StaticBlock.objects.create(name="Guide", html="<p>Guide</p>")
        Product.objects.filter(pk=product.pk).update(static_block=guide)

        html = manager.get(url("data", product)).content.decode()

        pencil = tag_attrs(html, r'<a [^>]*title="Edit static block"')
        assert pencil["href"] == f"/manage/static-block/{guide.id}/data?next={url('data', product)}"
        assert "hidden" not in pencil
        # The page shows this title while another block is chosen but not saved.
        assert pencil["data-unsaved-title"] == "Save first to edit this block"

    def test_after_a_rejected_save_the_edit_link_still_opens_the_saved_static_block(self, manager, product):
        guide = StaticBlock.objects.create(name="Guide", html="<p>Guide</p>")
        intro = StaticBlock.objects.create(name="Intro", html="<p>Intro</p>")
        Product.objects.filter(pk=product.pk).update(static_block=guide)
        data = form_data(manager.get(url("data", product)).context["form"])
        data.update(static_block=intro.id, slug="not a slug")

        html = manager.post(url("data", product), data).content.decode()

        pencil = tag_attrs(html, r'<a [^>]*title="Edit static block"')
        assert pencil["href"] == f"/manage/static-block/{guide.id}/data?next={url('data', product)}"

    def test_saving_stores_the_data_and_keeps_the_search_query(self, manager, product):
        data = form_data(manager.get(url("data", product)).context["form"])
        data["name"] = "Renamed"

        response = manager.post(url("data", product) + "?q=test", data)

        product.refresh_from_db()
        assert product.name == "Renamed"
        assert response["Location"] == url("data", product) + "?q=test"
        assert messages_of(response) == ["Product data has been saved."]

    def test_saving_keeps_the_search_query_of_the_referring_page(self, manager, product):
        data = form_data(manager.get(url("data", product)).context["form"])

        response = manager.post(
            url("data", product), data, HTTP_REFERER=f"http://testserver{url('data', product)}?q=lamp"
        )

        assert response["Location"] == url("data", product) + "?q=lamp"

    def test_form_action_keeps_the_search_query(self, manager, product):
        content = manager.get(url("data", product) + "?q=test").content.decode()

        assert f'action="{url("data", product)}?q=test"' in content

    def test_variant_links_to_its_base_product(self, manager, variant_product):
        content = manager.get(url("data", variant_product)).content.decode()

        assert "Base Product" in content
        assert url("data", variant_product.parent) in content

    def test_standard_product_has_no_base_product_link(self, manager, product):
        assert "Base Product" not in manager.get(url("data", product)).content.decode()

    def test_view_parameter_opens_the_product_in_the_shop(self, manager, product):
        response = manager.get(url("data", product) + "?view=1")

        assert response["Location"] == reverse("lfs_product", kwargs={"slug": product.slug})

    def test_delete_request_deletes_a_product_and_returns_to_the_products(self, manager, product):
        response = manager.delete(url("data", product))

        assert not Product.objects.filter(pk=product.pk).exists()
        assert response["Location"] == reverse("lfs_manage_products")

    def test_delete_request_on_a_variant_returns_to_its_parent(self, manager, variant_product):
        response = manager.delete(url("data", variant_product))

        assert not Product.objects.filter(pk=variant_product.pk).exists()
        assert response["Location"] == url("data", variant_product.parent)


class TestChangingTheType:
    """The type select on the data tab: switching away from "Product with variants" keeps the variants and asks
    first when there are any."""

    @pytest.fixture
    def lamp(self, shop) -> Product:
        """A product with variants with two variants, a variant property value and a property value of its own."""
        lamp, brass = with_variant("Lamp", "LAMP")
        Product.objects.create(name="Steel", slug="lamp-v2", sub_type=VARIANT, parent=lamp)
        colour = Property.objects.create(name="Colour", type=PROPERTY_SELECT_FIELD)
        ProductPropertyValue.objects.create(product=brass, property=colour, value="1", type=PROPERTY_VALUE_TYPE_VARIANT)
        ProductPropertyValue.objects.create(product=lamp, property=colour, value="1", type=PROPERTY_VALUE_TYPE_DEFAULT)
        return lamp

    def post_type(self, client: Client, product: Product, sub_type: str, **extra: str) -> HttpResponse:
        """Save the data tab of ``product`` unchanged but for its type."""
        data = form_data(client.get(url("data", product)).context["form"])
        data.update(sub_type=sub_type, **extra)
        return client.post(url("data", product), data)

    def data_form(self, client: Client, product: Product) -> str:
        """Return the HTML of the data tab's form (the sidebar's filter has a type select of its own)."""
        html = client.get(url("data", product)).content.decode()
        return re.search(r'<form id="product-data-form".*?</form>', html, re.S).group(0)

    def tab_keys(self, client: Client, product: Product) -> list[str]:
        """Return the keys of the tabs the product page shows."""
        return [key for key, _label, _url in client.get(url("data", product)).context["tabs"]]

    @pytest.mark.parametrize(
        "old, new",
        [
            (STANDARD_PRODUCT, CONFIGURABLE_PRODUCT),
            (CONFIGURABLE_PRODUCT, PRODUCT_WITH_VARIANTS),
            (PRODUCT_WITH_VARIANTS, STANDARD_PRODUCT),
        ],
    )
    def test_saving_stores_the_new_type_without_asking(self, manager, product, old, new):
        Product.objects.filter(pk=product.pk).update(sub_type=old)

        response = self.post_type(manager, product, new)

        assert response.status_code == 302
        assert messages_of(response) == ["Product data has been saved."]
        product.refresh_from_db()
        assert product.sub_type == new

    @pytest.mark.parametrize("sub_type", [VARIANT, "9", ""])
    def test_refuses_a_type_that_cannot_be_chosen(self, manager, product, sub_type):
        response = self.post_type(manager, product, sub_type)

        assert response.status_code == 200
        assert response.context["form"].errors["sub_type"]
        product.refresh_from_db()
        assert product.sub_type == STANDARD_PRODUCT

    def test_needs_the_permission_to_manage_the_shop(self, client, regular_user, manager, product):
        data = form_data(manager.get(url("data", product)).context["form"])
        client.force_login(regular_user)

        response = client.post(url("data", product), {**data, "sub_type": CONFIGURABLE_PRODUCT})

        assert response.status_code in (302, 403)
        product.refresh_from_db()
        assert product.sub_type == STANDARD_PRODUCT

    def test_offers_the_types_a_product_can_have(self, manager, product):
        select = re.search(r'<select name="sub_type".*?</select>', self.data_form(manager, product), re.S)

        assert re.findall(r'<option value="(\d)"', select.group(0)) == [
            STANDARD_PRODUCT,
            PRODUCT_WITH_VARIANTS,
            CONFIGURABLE_PRODUCT,
        ]

    def test_a_variant_has_no_type_select(self, manager, variant_product):
        assert 'name="sub_type"' not in self.data_form(manager, variant_product)

    def test_the_form_of_a_product_with_variants_asks_before_the_type_changes(self, manager, lamp):
        form = tag_attrs(self.data_form(manager, lamp), '<form id="product-data-form"')

        assert form["data-saved-sub-type"] == PRODUCT_WITH_VARIANTS
        assert form["data-type-change-confirm-url"] == reverse("lfs_manage_product_type_change", kwargs={"id": lamp.id})

    @pytest.mark.parametrize("sub_type", [STANDARD_PRODUCT, PRODUCT_WITH_VARIANTS])
    def test_the_form_of_a_product_without_variants_does_not_ask(self, manager, shop, sub_type):
        product = Product.objects.create(name="Spade", slug="spade", sub_type=sub_type)

        form = tag_attrs(self.data_form(manager, product), '<form id="product-data-form"')

        assert "data-type-change-confirm-url" not in form

    def test_the_confirmation_names_the_variants_and_submits_the_data_form(self, manager, lamp):
        html = manager.get(reverse("lfs_manage_product_type_change", kwargs={"id": lamp.id})).content.decode()

        assert "Change product type" in html
        assert (
            "This product has 2 variants. They stay stored but are no longer shown in the shop; switching back to "
            '"Product with variants" shows them again.'
        ) in html
        button = tag_attrs(html, '<button type="submit"')
        assert (button["form"], button["name"], button["value"]) == ("product-data-form", "confirm_type_change", "1")

    def test_the_confirmation_needs_the_permission_to_manage_the_shop(self, client, regular_user, lamp):
        client.force_login(regular_user)

        response = client.get(reverse("lfs_manage_product_type_change", kwargs={"id": lamp.id}))

        assert response.status_code in (302, 403)
        assert "variants" not in response.content.decode()

    @pytest.mark.parametrize("new", [STANDARD_PRODUCT, CONFIGURABLE_PRODUCT])
    def test_a_switch_away_from_variants_posted_without_confirmation_saves_nothing(self, manager, lamp, new):
        response = self.post_type(manager, lamp, new, name="Renamed")

        assert response.status_code == 200
        html = response.content.decode()
        assert "Not saved yet: the change of the type needs your confirmation." in html
        lamp.refresh_from_db()
        assert (lamp.sub_type, lamp.name) == (PRODUCT_WITH_VARIANTS, "Lamp")
        # The page still belongs to the stored product with variants, with the manager's input kept.
        assert "variants" in [key for key, _label, _url in response.context["tabs"]]
        assert response.context["form"]["name"].value() == "Renamed"

    def test_confirmed_switch_keeps_the_variants_and_properties_and_switching_back_shows_them_again(
        self, manager, lamp
    ):
        response = self.post_type(manager, lamp, STANDARD_PRODUCT, confirm_type_change="1")

        assert messages_of(response) == ["Product data has been saved."]
        lamp.refresh_from_db()
        assert lamp.sub_type == STANDARD_PRODUCT
        assert lamp.variants.count() == 2
        assert ProductPropertyValue.objects.filter(product__in=[lamp, *lamp.variants.all()]).count() == 2
        assert "variants" not in self.tab_keys(manager, lamp)

        response = self.post_type(manager, lamp, PRODUCT_WITH_VARIANTS)

        assert messages_of(response) == ["Product data has been saved."]
        assert "variants" in self.tab_keys(manager, lamp)
        variants_tab = manager.get(url("variants", lamp)).content.decode()
        assert "lamp-v1" in variants_tab and "lamp-v2" in variants_tab

    def test_a_product_with_variants_without_any_switches_without_asking(self, manager, shop):
        lamp = Product.objects.create(name="Lamp", slug="lamp", sub_type=PRODUCT_WITH_VARIANTS)

        response = self.post_type(manager, lamp, STANDARD_PRODUCT)

        assert response.status_code == 302
        lamp.refresh_from_db()
        assert lamp.sub_type == STANDARD_PRODUCT

    def test_the_shop_drops_the_variants_at_once_though_it_had_cached_them(self, manager, client, lamp):
        Product.objects.filter(slug="lamp-v1").update(active=True)
        lamp.active = True
        lamp.save()
        assert client.get(reverse("lfs_product", args=["lamp-v1"])).status_code == 200

        self.post_type(manager, lamp, STANDARD_PRODUCT, confirm_type_change="1")

        assert client.get(reverse("lfs_product", args=["lamp-v1"])).status_code == 404


class TestStockTab:
    def test_saving_stores_the_stock_data(self, manager, product):
        data = form_data(manager.get(url("stock", product)).context["form"])
        data.update({"stock-manage_stock_amount": "on", "stock-stock_amount": "12", "stock-weight": "2.5"})

        response = manager.post(url("stock", product), data)

        product.refresh_from_db()
        assert (product.manage_stock_amount, product.stock_amount, product.weight) == (True, 12, 2.5)
        assert response["Location"] == url("stock", product)
        assert messages_of(response) == ["Product stock data has been saved."]


class TestSEOTab:
    def test_saving_stores_the_meta_data(self, manager, product):
        response = manager.post(
            url("seo", product),
            {
                "active_meta_title": "on",
                "meta_title": "Lamp",
                "meta_keywords": "lamp, light",
                "meta_description": "A lamp",
            },
        )

        product.refresh_from_db()
        assert (product.active_meta_title, product.meta_title, product.meta_keywords) == (True, "Lamp", "lamp, light")
        assert response["Location"] == url("seo", product)
        assert messages_of(response) == ["SEO data has been saved."]

    def test_too_long_meta_title_is_refused(self, manager, product):
        response = manager.post(url("seo", product), {"meta_title": "A" * 201})

        product.refresh_from_db()
        assert product.meta_title != "A" * 201
        assert "meta_title" in response.context["form"].errors


class TestCategoriesTab:
    @staticmethod
    def garden_and_interior() -> dict[str, Category]:
        """Garden > Fences > Wooden, Garden > Decking and Interior > Lamps."""
        garden = Category.objects.create(name="Garden", slug="garden", position=10)
        interior = Category.objects.create(name="Interior", slug="interior", position=20)
        fences = Category.objects.create(name="Fences", slug="fences", parent=garden, position=10)
        return {
            "garden": garden,
            "interior": interior,
            "fences": fences,
            "wooden": Category.objects.create(name="Wooden", slug="wooden", parent=fences),
            "decking": Category.objects.create(name="Decking", slug="decking", parent=garden, position=20),
            "lamps": Category.objects.create(name="Lamps", slug="lamps", parent=interior),
        }

    @staticmethod
    def nodes_by_name(tree) -> dict:
        nodes = {}
        for node in tree:
            nodes[node["name"]] = node
            nodes.update(TestCategoriesTab.nodes_by_name(node["children"]))
        return nodes

    def test_saving_assigns_exactly_the_chosen_categories(self, manager, product):
        categories = self.garden_and_interior()
        product.categories.add(categories["lamps"])

        response = manager.post(url("categories", product), {"categories": [categories["wooden"].id]})

        assert list(product.categories.all()) == [categories["wooden"]]
        assert messages_of(response) == ["Categories have been saved."]

    def test_only_branches_with_a_chosen_category_are_open(self, manager, product):
        categories = self.garden_and_interior()
        product.categories.add(categories["wooden"])

        nodes = self.nodes_by_name(manager.get(url("categories", product)).context["category_tree"])

        assert {name: node["open"] for name, node in nodes.items() if node["children"]} == {
            "Garden": True,
            "Fences": True,
            "Interior": False,
        }
        assert [name for name, node in nodes.items() if node["checked"]] == ["Wooden"]

    def test_each_category_carries_its_path(self, manager, product):
        self.garden_and_interior()

        nodes = self.nodes_by_name(manager.get(url("categories", product)).context["category_tree"])

        assert nodes["Wooden"]["path"] == "Garden › Fences › Wooden"
        assert nodes["Garden"]["path"] == "Garden"

    def test_the_tree_takes_as_many_queries_for_many_categories_as_for_few(self, manager, product):
        categories = self.garden_and_interior()
        with CaptureQueriesContext(connection) as few:
            manager.get(url("categories", product))

        parent = categories["wooden"]
        for i in range(10):
            parent = Category.objects.create(name=f"Level {i}", slug=f"level-{i}", parent=parent)
        with CaptureQueriesContext(connection) as many:
            manager.get(url("categories", product))

        assert len(many) == len(few)


class TestImagesTab:
    def test_toggling_active_images(self, manager, product):
        response = manager.post(url("images", product), {"toggle_active_images": "1", "active_images": "1"})

        product.refresh_from_db()
        assert product.active_images is True
        assert messages_of(response) == ["Active images has been updated."]

    def test_deleting_selected_images(self, manager, product):
        image = Image.objects.create(content=product, title="test.jpg", position=10)

        response = manager.post(url("images", product), {"action": "delete", f"delete-{image.id}": "1"})

        assert not Image.objects.filter(id=image.id).exists()
        assert messages_of(response) == ["Images have been deleted."]

    def test_a_deleted_image_is_gone_from_the_product_images(self, manager, product, settings):
        settings.CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
        image = Image.objects.create(content=product, title="test.jpg", position=10)
        assert list(Product.objects.get(pk=product.pk).get_images()) == [image]

        manager.post(url("images", product), {"action": "delete", f"delete-{image.id}": "1"})

        assert list(Product.objects.get(pk=product.pk).get_images()) == []

    def test_updating_images_stores_the_title_and_renumbers_the_positions(self, manager, product):
        image = Image.objects.create(content=product, title="old.jpg", position=10)

        manager.post(
            url("images", product), {"action": "update", f"title-{image.id}": "new.jpg", f"position-{image.id}": "20"}
        )

        image.refresh_from_db()
        assert (image.title, image.position) == ("new.jpg", 10)


class TestAttachmentsTab:
    def test_deleting_selected_attachments(self, manager, product):
        attachment = ProductAttachment.objects.create(product=product, title="test.pdf", position=10)

        response = manager.post(url("attachments", product), {"action": "delete", f"delete-{attachment.id}": "1"})

        assert not ProductAttachment.objects.filter(id=attachment.id).exists()
        assert messages_of(response) == ["Attachment has been deleted."]

    def test_updating_attachments(self, manager, product):
        attachment = ProductAttachment.objects.create(product=product, title="old.pdf", position=10, description="old")

        manager.post(
            url("attachments", product),
            {
                "action": "update",
                f"title-{attachment.id}": "new.pdf",
                f"position-{attachment.id}": "20",
                f"description-{attachment.id}": "new",
            },
        )

        attachment.refresh_from_db()
        assert (attachment.title, attachment.position, attachment.description) == ("new.pdf", 10, "new")


class TestAccessoriesTab:
    def test_toggling_active_accessories(self, manager, product):
        response = manager.post(url("accessories", product), {"action": "toggle_active", "active_accessories": "1"})

        product.refresh_from_db()
        assert product.active_accessories is True
        assert messages_of(response) == ["Accessories have been updated."]

    def test_toggling_by_htmx_shows_no_message(self, manager, product):
        response = manager.post(
            url("accessories", product), {"action": "toggle_active", "active_accessories": "1"}, HTTP_HX_REQUEST="true"
        )

        product.refresh_from_db()
        assert product.active_accessories is True
        assert messages_of(response) == []

    def test_adding_accessories(self, manager, product):
        accessory = Product.objects.create(name="Accessory", slug="accessory")

        response = manager.post(url("accessories", product), {"action": "add", f"product-{accessory.id}": "1"})

        assert ProductAccessories.objects.filter(product=product, accessory=accessory).exists()
        assert messages_of(response) == ["Accessories have been added."]

    def test_removing_accessories(self, manager, product):
        accessory = Product.objects.create(name="Accessory", slug="accessory")
        ProductAccessories.objects.create(product=product, accessory=accessory, position=10)

        response = manager.post(url("accessories", product), {"action": "remove", f"accessory-{accessory.id}": "1"})

        assert not ProductAccessories.objects.filter(product=product, accessory=accessory).exists()
        assert messages_of(response) == ["Accessories have been removed."]

    def test_saving_quantities_and_renumbering_positions(self, manager, product):
        accessory = Product.objects.create(name="Accessory", slug="accessory")
        pa = ProductAccessories.objects.create(product=product, accessory=accessory, position=10, quantity=1)

        manager.post(
            url("accessories", product),
            {"action": "save", f"quantity-{accessory.id}": "5", f"position-{accessory.id}": "20"},
        )

        pa.refresh_from_db()
        assert (pa.quantity, pa.position) == (5, 10)

    def test_filter_limits_the_offered_products(self, manager, product):
        apple = Product.objects.create(name="Apple Product", slug="apple-product")
        Product.objects.create(name="Banana Product", slug="banana-product")

        top_level, _ = available_ids(manager.get(url("accessories", product) + "?filter=apple"))

        assert top_level == [apple.id]

    @pytest.mark.parametrize("search", ["", "Widget", "WIDGET-99"])
    def test_variants_are_offered_under_their_parent(self, manager, product, search):
        parent, variant = with_variant(parent_sku="SKU-WIDGET-99")

        top_level, variants = available_ids(manager.get(url("accessories", product) + f"?filter={search}"))

        assert parent.id in top_level
        assert variant.id not in top_level
        assert variants[parent.id] == [variant.id]

    @pytest.mark.parametrize("tab", ["accessories", "related"])
    def test_a_page_number_that_is_no_number_shows_the_first_page(self, manager, product, tab):
        offered = [Product.objects.create(name=f"Offer {i}", slug=f"offer-{i}") for i in range(3)]

        response = manager.get(url(tab, product) + "?amount=2&page=abc")

        assert response.context["available_page"].number == 1
        assert [p.id for p in response.context["available_page"].object_list] == [o.id for o in offered[:2]]

    @pytest.mark.parametrize("tab", ["accessories", "related"])
    def test_a_page_number_past_the_end_shows_the_last_page(self, manager, product, tab):
        offered = [Product.objects.create(name=f"Offer {i}", slug=f"offer-{i}") for i in range(3)]

        response = manager.get(url(tab, product) + "?amount=2&page=99")

        assert response.context["available_page"].number == 2
        assert [p.id for p in response.context["available_page"].object_list] == [offered[2].id]


class TestRelatedProductsTab:
    def test_toggling_active_related_products(self, manager, product):
        response = manager.post(url("related", product), {"action": "toggle_active", "active_related_products": "1"})

        product.refresh_from_db()
        assert product.active_related_products is True
        assert messages_of(response) == ["Related products have been updated."]

    def test_toggling_by_htmx_shows_no_message(self, manager, product):
        response = manager.post(
            url("related", product), {"action": "toggle_active", "active_related_products": "1"}, HTTP_HX_REQUEST="true"
        )

        product.refresh_from_db()
        assert product.active_related_products is True
        assert messages_of(response) == []

    def test_adding_related_products(self, manager, product):
        related = Product.objects.create(name="Related", slug="related")

        response = manager.post(url("related", product), {"action": "add", f"product-{related.id}": "1"})

        assert product.related_products.filter(pk=related.pk).exists()
        assert messages_of(response) == ["Related products have been added."]

    def test_removing_related_products(self, manager, product):
        related = Product.objects.create(name="Related", slug="related")
        product.related_products.add(related)

        response = manager.post(url("related", product), {"action": "remove", f"product-{related.id}": "1"})

        assert not product.related_products.filter(pk=related.pk).exists()
        assert messages_of(response) == ["Related products have been removed."]

    def test_lists_the_related_products_by_name(self, manager, product):
        second = Product.objects.create(name="Related 2", slug="related-2")
        first = Product.objects.create(name="Related 1", slug="related-1")
        product.related_products.add(second, first)

        response = manager.get(url("related", product))

        assert list(response.context["related_products"]) == [first, second]

    def test_offers_neither_the_product_itself_nor_products_already_related(self, manager, product):
        related = Product.objects.create(name="Related", slug="related")
        other = Product.objects.create(name="Other", slug="other")
        product.related_products.add(related)

        top_level, _ = available_ids(manager.get(url("related", product)))

        assert top_level == [other.id]

    def test_filter_limits_the_offered_products(self, manager, product):
        apple = Product.objects.create(name="Apple Product", slug="apple-product")
        Product.objects.create(name="Banana Product", slug="banana-product")

        top_level, _ = available_ids(manager.get(url("related", product) + "?filter=apple"))

        assert top_level == [apple.id]

    @pytest.mark.parametrize("search", ["", "Widget", "WIDGET-99"])
    def test_variants_are_offered_under_their_parent(self, manager, product, search):
        parent, variant = with_variant(parent_sku="SKU-WIDGET-99")

        top_level, variants = available_ids(manager.get(url("related", product) + f"?filter={search}"))

        assert parent.id in top_level
        assert variant.id not in top_level
        assert variants[parent.id] == [variant.id]


class TestVariantsTab:
    def test_deleting_the_default_variant_clears_the_default(self, manager, product):
        variant = Product.objects.create(name="Variant", slug="variant", parent=product, sub_type=VARIANT)
        product.default_variant = variant
        product.save()

        response = manager.post(url("variants", product), {"action": "delete", f"delete-{variant.id}": "1"})

        assert not Product.objects.filter(id=variant.id).exists()
        product.refresh_from_db()
        assert product.default_variant_id is None
        assert messages_of(response) == ["Variants have been deleted."]

    def test_updating_variants_stores_their_data_and_the_default_variant(self, manager, product):
        variant = Product.objects.create(name="Variant", slug="variant", sku="VAR001", parent=product, sub_type=VARIANT)

        response = manager.post(
            url("variants", product),
            {
                "action": "update",
                f"variant-{variant.id}": "1",
                f"name-{variant.id}": "Updated Variant",
                f"sku-{variant.id}": "UPD001",
                f"price-{variant.id}": "15.0",
                f"active-{variant.id}": "1",
                f"active_price-{variant.id}": "1",
                f"active_sku-{variant.id}": "1",
                f"active_name-{variant.id}": "1",
                f"position-{variant.id}": "20",
                "default_variant": str(variant.id),
            },
        )

        variant.refresh_from_db()
        assert (variant.name, variant.sku, variant.price) == ("Updated Variant", "UPD001", 15.0)
        assert variant.active and variant.active_price and variant.active_sku and variant.active_name
        assert variant.variant_position == 10
        product.refresh_from_db()
        assert product.default_variant_id == variant.id
        assert messages_of(response) == ["Variants have been saved."]

    def test_adding_variants_creates_one_per_option_with_slug_and_properties(self, manager, product):
        group = PropertyGroup.objects.create(name="Group")
        colour = Property.objects.create(name="Colour", title="Colour", type=PROPERTY_SELECT_FIELD, variants=True)
        group.properties.add(colour)
        red = PropertyOption.objects.create(name="Red", property=colour)
        blue = PropertyOption.objects.create(name="Blue", property=colour)
        product.property_groups.add(group)

        response = manager.post(
            url("variants", product), {"action": "add_variants", f"property_{group.id}_{colour.id}": "all"}
        )

        variants = Product.objects.filter(parent=product).order_by("variant_position")
        assert [v.slug for v in variants] == [f"{product.slug}-red", f"{product.slug}-blue"]
        assert [v.sku for v in variants] == [f"{product.sku}-1", f"{product.sku}-2"]
        values = ProductPropertyValue.objects.filter(product__in=variants, property=colour)
        assert sorted(v.value for v in values) == sorted([str(red.id), str(blue.id)])
        assert messages_of(response) == ["Variants have been added."]

    def test_adding_a_variant_of_a_local_property(self, manager, product):
        """The form names local properties property_0_<id> (no property group)."""
        size = Property.objects.create(name="Size", title="Size", type=PROPERTY_SELECT_FIELD)
        medium = PropertyOption.objects.create(name="M", property=size)
        ProductsPropertiesRelation.objects.create(product=product, property=size, position=1)

        manager.post(url("variants", product), {"action": "add_variants", f"property_0_{size.id}": medium.id})

        variant = Product.objects.get(parent=product)
        assert variant.slug == f"{product.slug}-m"
        assert ProductPropertyValue.objects.filter(product=variant, property=size, value=str(medium.id)).exists()

    @pytest.mark.parametrize("option_id", ["abc", "999999"])
    def test_adding_a_variant_with_an_invalid_option_shows_a_message(self, manager, product, option_id):
        size = Property.objects.create(name="Size", title="Size", type=PROPERTY_SELECT_FIELD)
        ProductsPropertiesRelation.objects.create(product=product, property=size, position=1)

        response = manager.post(
            url("variants", product), {"action": "add_variants", f"property_0_{size.id}": option_id}
        )

        assert not Product.objects.filter(parent=product).exists()
        assert messages_of(response) == ["Invalid option."]

    def test_added_variant_gets_a_unique_slug(self, manager, product):
        group = PropertyGroup.objects.create(name="Group")
        colour = Property.objects.create(name="Colour", title="Colour", type=PROPERTY_SELECT_FIELD, variants=True)
        group.properties.add(colour)
        red = PropertyOption.objects.create(name="Red", property=colour)
        product.property_groups.add(group)
        Product.objects.create(name="Taken", slug=f"{product.slug}-red")

        manager.post(
            url("variants", product), {"action": "add_variants", f"property_{group.id}_{colour.id}": str(red.id)}
        )

        assert Product.objects.get(parent=product).slug == f"{product.slug}-red-1"

    def test_changing_the_display_type(self, manager, product):
        response = manager.post(url("variants", product), {"action": "edit_sub_type", "variants_display_type": "1"})

        product.refresh_from_db()
        assert product.variants_display_type == 1
        assert messages_of(response) == ["Sub type has been saved."]

    def test_assigning_property_groups(self, manager, product):
        group = PropertyGroup.objects.create(name="Group")

        response = manager.post(
            url("variants", product), {"action": "update_property_groups", "selected-property-groups": [str(group.id)]}
        )

        assert group.products.filter(pk=product.pk).exists()
        assert messages_of(response) == ["Property groups have been updated."]

    def test_links_each_variant_to_its_management_and_shop_page(self, manager, product):
        variant = Product.objects.create(parent=product, name="Variant", slug="variant", sub_type=VARIANT)

        content = manager.get(url("variants", product)).content.decode()

        assert url("data", variant) in content
        assert url("data", variant) + "?view=1" in content

    def test_deleting_skips_keys_without_a_variant_id(self, manager, product):
        variant = Product.objects.create(name="Variant", slug="variant", parent=product, sub_type=VARIANT)

        response = manager.post(
            url("variants", product), {"action": "delete", "delete-abc": "1", f"delete-{variant.id}": "1"}
        )

        assert not Product.objects.filter(id=variant.id).exists()
        assert messages_of(response) == ["Variants have been deleted."]

    def test_updating_skips_keys_without_a_variant_id(self, manager, product):
        variant = Product.objects.create(name="Variant", slug="variant", parent=product, sub_type=VARIANT)

        response = manager.post(
            url("variants", product),
            {"action": "update", "variant-abc": "1", f"variant-{variant.id}": "1", f"name-{variant.id}": "New"},
        )

        variant.refresh_from_db()
        assert variant.name == "New"
        assert messages_of(response) == ["Variants have been saved."]

    @pytest.mark.parametrize("key", ["property-abc", "property-{variant}|{group}|abc", "property-{variant}|abc|{prop}"])
    def test_updating_skips_broken_property_keys(self, manager, product, key):
        group = PropertyGroup.objects.create(name="Group")
        colour = Property.objects.create(name="Colour", title="Colour", type=PROPERTY_SELECT_FIELD, variants=True)
        group.properties.add(colour)
        red = PropertyOption.objects.create(name="Red", property=colour)
        product.property_groups.add(group)
        variant = Product.objects.create(name="Variant", slug="variant", parent=product, sub_type=VARIANT)

        response = manager.post(
            url("variants", product),
            {"action": "update", key.format(variant=variant.id, group=group.id, prop=colour.id): str(red.id)},
        )

        assert response.status_code == 200
        assert not ProductPropertyValue.objects.filter(product=variant).exists()
        assert messages_of(response) == ["Variants have been saved."]

    def test_deleting_a_local_property(self, manager, product):
        size = Property.objects.create(name="Size", title="Size", type=PROPERTY_SELECT_FIELD, local=True)
        ProductsPropertiesRelation.objects.create(product=product, property=size, position=1)

        response = manager.post(url("variants", product), {"action": "delete_local_property", "property_id": size.id})

        assert not Property.objects.filter(id=size.id).exists()
        assert messages_of(response) == ["Property has been deleted."]

    def test_deleting_a_local_property_option(self, manager, product):
        size = Property.objects.create(name="Size", title="Size", type=PROPERTY_SELECT_FIELD, local=True)
        ProductsPropertiesRelation.objects.create(product=product, property=size, position=1)
        medium = PropertyOption.objects.create(name="M", property=size)

        response = manager.post(
            url("variants", product), {"action": "delete_local_property_option", "option_id": medium.id}
        )

        assert not PropertyOption.objects.filter(id=medium.id).exists()
        assert messages_of(response) == ["Option has been deleted."]

    @pytest.mark.parametrize("property_id", ["", "abc", "999999"])
    def test_deleting_an_invalid_local_property_shows_a_message(self, manager, product, property_id):
        response = manager.post(
            url("variants", product), {"action": "delete_local_property", "property_id": property_id}
        )

        assert messages_of(response) == ["Invalid property."]

    @pytest.mark.parametrize("property_id", ["", "abc", "999999"])
    def test_moving_an_invalid_local_property_shows_a_message(self, manager, product, property_id):
        response = manager.post(
            url("variants", product), {"action": "move_local_property", "property_id": property_id, "direction": "up"}
        )

        assert messages_of(response) == ["Invalid property."]

    @pytest.mark.parametrize("option_id", ["", "abc", "999999"])
    def test_deleting_an_invalid_local_property_option_shows_a_message(self, manager, product, option_id):
        response = manager.post(
            url("variants", product), {"action": "delete_local_property_option", "option_id": option_id}
        )

        assert messages_of(response) == ["Invalid option."]

    def test_variant_whose_option_is_gone_shows_no_option_selected(self, manager, product):
        group = PropertyGroup.objects.create(name="Group")
        colour = Property.objects.create(name="Colour", title="Colour", type=PROPERTY_SELECT_FIELD, variants=True)
        group.properties.add(colour)
        PropertyOption.objects.create(name="Red", property=colour)
        product.property_groups.add(group)
        variant = Product.objects.create(name="Variant", slug="variant", parent=product, sub_type=VARIANT)
        ProductPropertyValue.objects.create(
            product=variant, property=colour, property_group=group, value="999999", type=PROPERTY_VALUE_TYPE_VARIANT
        )

        response = manager.get(url("variants", product))

        [row] = response.context["variants"]
        assert [o["selected"] for o in row["properties"][0]["options"]] == [False]


class TestPropertiesTab:
    def test_marks_the_assigned_property_groups(self, manager, product):
        assigned = PropertyGroup.objects.create(name="Assigned")
        PropertyGroup.objects.create(name="Other")
        product.property_groups.add(assigned)

        groups = manager.get(url("properties", product)).context["shop_property_groups"]

        assert [g["name"] for g in groups if g["selected"]] == ["Assigned"]

    def test_updating_property_groups_assigns_the_selected_and_removes_the_others(self, manager, product):
        selected = PropertyGroup.objects.create(name="Selected")
        removed = PropertyGroup.objects.create(name="Removed")
        product.property_groups.add(removed)

        response = manager.post(
            url("properties", product),
            {"action": "update_property_groups", "selected-property-groups": [str(selected.id)]},
        )

        assert list(product.property_groups.all()) == [selected]
        assert response["Location"] == url("properties", product)
        assert messages_of(response) == ["Property groups have been updated."]

    def test_updating_a_property_stores_its_value(self, manager, product):
        group = PropertyGroup.objects.create(name="Group")
        prop = Property.objects.create(name="Colour", title="Colour", type=PROPERTY_SELECT_FIELD)
        option = PropertyOption.objects.create(name="Red", property=prop)
        product.property_groups.add(group)

        response = manager.post(
            url("properties", product),
            {
                "action": "update_properties",
                "type": str(PROPERTY_VALUE_TYPE_DEFAULT),
                f"property-{group.id}-{prop.id}": [str(option.id)],
            },
        )

        values = ProductPropertyValue.objects.filter(product=product, property=prop, type=PROPERTY_VALUE_TYPE_DEFAULT)
        assert [v.value for v in values] == [str(option.id)]
        assert response["Location"] == url("properties", product)
        assert messages_of(response) == ["Properties have been updated."]

    def test_a_filterable_property_stores_several_values(self, manager, product):
        group = PropertyGroup.objects.create(name="Group")
        prop = Property.objects.create(name="Colour", title="Colour", type=PROPERTY_SELECT_FIELD, filterable=True)
        red = PropertyOption.objects.create(name="Red", property=prop)
        blue = PropertyOption.objects.create(name="Blue", property=prop)
        product.property_groups.add(group)

        manager.post(
            url("properties", product),
            {
                "action": "update_properties",
                "type": str(PROPERTY_VALUE_TYPE_FILTER),
                f"property-{group.id}-{prop.id}": [str(red.id), str(blue.id)],
            },
        )

        values = ProductPropertyValue.objects.filter(product=product, property=prop, type=PROPERTY_VALUE_TYPE_FILTER)
        assert sorted(v.value for v in values) == sorted([str(red.id), str(blue.id)])


class TestDeleteProduct:
    def test_confirmation_page_names_the_product(self, manager, product):
        response = manager.get(reverse("lfs_manage_delete_product_confirm", kwargs={"id": product.id}))

        assert response.context["product"] == product

    def test_deleting_returns_to_the_product_list(self, manager, product):
        response = manager.post(reverse("lfs_manage_delete_product", kwargs={"id": product.id}))

        assert not Product.objects.filter(id=product.id).exists()
        assert response["Location"] == reverse("lfs_manage_products_list")
        assert messages_of(response) == ["Product has been deleted."]


class TestProductFilters:
    def test_applying_filters_in_the_list_stores_them_and_returns_to_the_list(self, manager, shop):
        response = manager.post(reverse("lfs_apply_product_filters_list"), {"name": " Apple ", "status": "active"})

        assert manager.session["product-filters"] == {"name": "Apple", "status": "active"}
        assert response["Location"] == reverse("lfs_manage_products_list")

    def test_applying_filters_on_a_product_returns_to_the_product(self, manager, product):
        response = manager.post(reverse("lfs_apply_product_filters", kwargs={"id": product.id}), {"name": "Apple"})

        assert response["Location"] == url("data", product)

    def test_applying_filters_changes_only_the_submitted_fields(self, manager, product):
        set_session(manager, **{"product-page-filters": {"name": "Apple", "sku": "APP001", "sub_type": "0"}})

        manager.post(
            reverse("lfs_apply_product_filters", kwargs={"id": product.id}), {"sub_type": "", "status": "active"}
        )

        assert manager.session["product-page-filters"] == {"name": "Apple", "sku": "APP001", "status": "active"}

    def test_filters_applied_on_a_product_leave_those_of_the_list_alone(self, manager, product):
        set_session(manager, **{"product-filters": {"stock": "out"}})

        manager.post(reverse("lfs_apply_product_filters", kwargs={"id": product.id}), {"status": "active"})

        assert (manager.session["product-filters"], manager.session["product-page-filters"]) == (
            {"stock": "out"},
            {"status": "active"},
        )

    def test_filters_applied_in_the_list_leave_those_of_the_products_alone(self, manager, product):
        set_session(manager, **{"product-page-filters": {"stock": "out"}})

        manager.post(reverse("lfs_apply_product_filters_list"), {"status": "active"})

        assert (manager.session["product-filters"], manager.session["product-page-filters"]) == (
            {"status": "active"},
            {"stock": "out"},
        )

    def test_applying_filters_keeps_the_search_query(self, manager, product):
        response = manager.post(
            reverse("lfs_apply_product_filters", kwargs={"id": product.id}), {"sub_type": "0", "q": "Apple"}
        )

        location = urlparse(response["Location"])
        assert (location.path, parse_qs(location.query)) == (url("data", product), {"q": ["Apple"]})

    def test_invalid_filters_are_refused_with_a_message(self, manager, shop):
        response = manager.post(reverse("lfs_apply_product_filters_list"), {"sub_type": "no-such-type"})

        assert "product-filters" not in manager.session
        assert messages_of(response) == ["Invalid filter data."]

    def test_resetting_filters_clears_them_and_keeps_the_search_query(self, manager, product):
        set_session(manager, **{"product-page-filters": {"name": "Apple"}})

        response = manager.get(reverse("lfs_reset_product_filters", kwargs={"id": product.id}) + "?q=Apple")

        assert "product-page-filters" not in manager.session
        location = urlparse(response["Location"])
        assert (location.path, parse_qs(location.query)) == (url("data", product), {"q": ["Apple"]})

    def test_resetting_the_filters_of_a_product_leaves_those_of_the_list_alone(self, manager, product):
        set_session(manager, **{"product-filters": {"stock": "out"}, "product-page-filters": {"name": "Apple"}})

        manager.get(reverse("lfs_reset_product_filters", kwargs={"id": product.id}))

        assert (manager.session["product-filters"], "product-page-filters" in manager.session) == (
            {"stock": "out"},
            False,
        )

    def test_resetting_the_filters_of_the_list_leaves_those_of_the_products_alone(self, manager, shop):
        set_session(manager, **{"product-filters": {"stock": "out"}, "product-page-filters": {"name": "Apple"}})

        manager.get(reverse("lfs_reset_product_filters_list"))

        assert ("product-filters" in manager.session, manager.session["product-page-filters"]) == (
            False,
            {"name": "Apple"},
        )

    def test_resetting_filters_without_filters_returns_to_the_list(self, manager, shop):
        response = manager.get(reverse("lfs_reset_product_filters_list"))

        assert response["Location"] == reverse("lfs_manage_products_list")


class TestProductSidebar:
    """The product list beside each product tab follows the search query and the stored filters."""

    def sidebar(self, manager: Client, product: Product, query: str = "") -> list[str]:
        """Return the names of the products in the sidebar of the data tab."""
        return [p.name for p in manager.get(url("data", product) + query).context["products"]]

    def test_filters_by_the_stored_product_type(self, manager, product):
        Product.objects.create(name="With Variants", slug="with-variants", sub_type=PRODUCT_WITH_VARIANTS)
        Product.objects.create(name="Configurable", slug="configurable", sub_type=CONFIGURABLE_PRODUCT)

        set_session(manager, **{"product-page-filters": {"sub_type": STANDARD_PRODUCT}})
        assert self.sidebar(manager, product) == [product.name]
        set_session(manager, **{"product-page-filters": {"sub_type": CONFIGURABLE_PRODUCT}})
        assert self.sidebar(manager, product) == ["Configurable"]

    @requires_bulk_prices
    def test_filters_by_the_stored_price_calculator(self, manager, product):
        Product.objects.create(name="Bulk", slug="bulk", price_calculator=BULK_PRICES)
        set_session(manager, **{"product-page-filters": {"price_calculator": BULK_PRICES}})

        assert self.sidebar(manager, product) == ["Bulk"]

    def test_combines_the_search_query_with_the_stored_filters(self, manager, shop):
        apple = Product.objects.create(name="Apple Standard", slug="apple-standard", sub_type=STANDARD_PRODUCT)
        Product.objects.create(name="Banana Standard", slug="banana-standard", sub_type=STANDARD_PRODUCT)
        Product.objects.create(name="Apple Configurable", slug="apple-configurable", sub_type=CONFIGURABLE_PRODUCT)
        set_session(manager, **{"product-page-filters": {"sub_type": STANDARD_PRODUCT}})

        assert self.sidebar(manager, apple, "?q=Apple") == ["Apple Standard"]

    def test_ignores_the_filters_of_the_list(self, manager, product):
        Product.objects.create(name="Sold Out", slug="sold-out", manage_stock_amount=True, stock_amount=0)
        set_session(manager, **{"product-filters": {"name": "Sold"}})

        assert self.sidebar(manager, product) == ["Sold Out", product.name]

    @pytest.mark.parametrize("fixture", ["product", "variant_product"])
    def test_the_filter_fields_do_not_take_the_ids_of_the_product_fields(self, manager, fixture, request):
        html = manager.get(url("data", request.getfixturevalue(fixture))).content.decode()
        ids = re.findall(r'\sid="([^"]+)"', html)

        assert sorted({i for i in ids if ids.count(i) > 1}) == []

    def test_filter_form_shows_every_stored_filter(self, manager, product):
        set_session(
            manager,
            **{
                "product-page-filters": {
                    "name": "Apple",
                    "sku": "APP001",
                    "sub_type": STANDARD_PRODUCT,
                    "price_calculator": "lfs.gross_price.calculator.GrossPriceCalculator",
                    "status": "inactive",
                    "stock": "out",
                }
            },
        )
        html = manager.get(url("data", product)).content.decode()
        action = reverse("lfs_apply_product_filters", kwargs={"id": product.id})
        form = re.search(rf'<form method="post" action="{action}".*?</form>', html, re.S).group(0)

        shown = {
            "name": tag_attrs(form, r'<input[^>]*name="name"').get("value"),
            "sku": tag_attrs(form, r'<input[^>]*name="sku"').get("value"),
        }
        for field in ("sub_type", "price_calculator", "status", "stock"):
            select = re.search(rf'<select name="{field}".*?</select>', form, re.S).group(0)
            shown[field] = re.search(r'<option value="([^"]*)" selected>', select).group(1)
        assert shown == {
            "name": "Apple",
            "sku": "APP001",
            "sub_type": STANDARD_PRODUCT,
            "price_calculator": "lfs.gross_price.calculator.GrossPriceCalculator",
            "status": "inactive",
            "stock": "out",
        }


def many_products(count: int) -> list[Product]:
    """Create ``count`` standard products named so that they sort in the order they were created."""
    return [Product.objects.create(name=f"Product {n:03}", slug=f"product-{n:03}", active=True) for n in range(count)]


def sidebar_ids(html: str) -> list[int]:
    """Return the ids of the products and variants the sidebar links, in the order it lists them."""
    sidebar = html[html.index('id="products-list"') : html.index("</aside>")] if "</aside>" in html else html
    return [int(i) for i in re.findall(r'href="/manage/product/(\d+)/data/', sidebar)]


def next_page_url(html: str) -> str | None:
    """Return the URL the sidebar loads the next products from when its end scrolls into view."""
    match = re.search(r'<div[^>]*hx-trigger="intersect once"[^>]*>', html)
    return tag_attrs(match.group(0), "<div")["hx-get"].replace("&amp;", "&") if match else None


class TestProductSidebarPages:
    """The sidebar lists the products page by page; the next page is loaded when its end scrolls into view."""

    def test_lists_the_first_fifty_products_and_where_the_next_ones_come_from(self, manager, shop):
        products = many_products(60)

        html = manager.get(url("data", products[0])).content.decode()

        assert sidebar_ids(html) == [p.id for p in products[:50]]
        assert next_page_url(html) == reverse("lfs_manage_product_sidebar", kwargs={"id": products[0].id}) + "?page=2"

    def test_the_next_page_lists_the_following_products_and_ends_the_list(self, manager, shop):
        products = many_products(60)
        html = manager.get(url("data", products[0])).content.decode()

        page = manager.get(next_page_url(html)).content.decode()

        assert (sidebar_ids(page), next_page_url(page)) == ([p.id for p in products[50:]], None)

    def test_lists_the_products_up_to_the_page_of_the_open_product(self, manager, shop):
        products = many_products(120)

        html = manager.get(url("data", products[75])).content.decode()

        assert sidebar_ids(html) == [p.id for p in products[:100]]
        assert next_page_url(html).endswith("?page=3")

    def test_the_next_page_keeps_the_search_query(self, manager, shop):
        products = many_products(60)
        Product.objects.create(name="Other", slug="other")

        html = manager.get(url("data", products[0]) + "?q=Product").content.decode()
        page = manager.get(next_page_url(html)).content.decode()

        assert sidebar_ids(page) == [p.id for p in products[50:]]

    def test_the_next_page_keeps_the_stored_filters(self, manager, shop):
        products = many_products(60)
        products[55].active = False
        products[55].save()
        set_session(manager, **{"product-page-filters": {"status": "active"}})

        html = manager.get(url("data", products[0])).content.decode()
        page = manager.get(next_page_url(html)).content.decode()

        assert products[55].id not in sidebar_ids(page)
        assert len(sidebar_ids(html) + sidebar_ids(page)) == 59

    def test_lists_the_variants_only_of_the_open_variants_product(self, manager, shop):
        parent, variant = with_variant()
        other, other_variant = with_variant("Other Cord", "OC-PARENT")

        html = manager.get(url("data", variant)).content.decode()

        assert sidebar_ids(html) == [other.id, parent.id, variant.id]
        assert 'id="active-product"' in html[html.index(f"/manage/product/{variant.id}/data/") - 400 :]

    def test_loads_the_variants_of_a_product_when_asked(self, manager, shop):
        parent, variant = with_variant()

        html = manager.get(reverse("lfs_manage_product_sidebar_variants", kwargs={"id": parent.id})).content.decode()

        assert sidebar_ids(html) == [variant.id]

    def test_shows_how_many_variants_a_product_has(self, manager, shop):
        parent, variant = with_variant()
        Product.objects.create(name="", slug="wc-v2", sub_type=VARIANT, parent=parent)

        html = manager.get(url("data", parent)).content.decode()

        assert re.search(r'<span class="badge[^"]*">2</span>', html)

    def test_takes_as_many_queries_for_many_products_as_for_few(self, manager, shop):
        def queries() -> int:
            with CaptureQueriesContext(connection) as context:
                manager.get(url("data", first))
            return len(context.captured_queries)

        first, _ = with_variant("A Cord", "A-PARENT")
        few = queries()
        for n in range(10):
            with_variant(f"Cord {n}", f"C{n}-PARENT")
        assert queries() == few

    @pytest.mark.parametrize("name", ["lfs_manage_product_sidebar", "lfs_manage_product_sidebar_variants"])
    def test_needs_the_manage_shop_permission(self, client, product, name):
        response = client.get(reverse(name, kwargs={"id": product.id}))

        assert response.status_code == 302
        assert "/login/" in response["Location"]


class TestProductList:
    def list_page(self, manager: Client, query: str = "") -> HttpResponse:
        """Return the product list page."""
        return manager.get(reverse("lfs_manage_products_list") + query)

    def test_is_linked_in_the_catalog_menu(self, manager, product):
        content = manager.get(url("data", product)).content.decode()

        assert f'href="{reverse("lfs_manage_products_list")}"' in content

    def test_shows_categories_price_stock_and_type_of_each_product(self, manager, category, shop):
        product = Product.objects.create(
            name="Shown", slug="shown", price=10.0, active=True, manage_stock_amount=True, stock_amount=5
        )
        product.categories.add(category)

        [row] = self.list_page(manager).context["products_with_data"]

        assert row["product"] == product
        assert row["categories"] == "Test Category"
        assert (row["price"], row["stock"], row["active"]) == (10.0, 5, True)
        assert row["sub_type_display"] == PRODUCT_TYPE_LOOKUP[product.sub_type]

    def test_hides_the_stock_when_it_is_not_managed(self, manager, shop):
        Product.objects.create(name="Unmanaged", slug="unmanaged", manage_stock_amount=False, stock_amount=5)

        [row] = self.list_page(manager).context["products_with_data"]

        assert row["stock"] is None

    def test_shows_at_most_three_categories(self, manager, product):
        from lfs.catalog.models import Category

        for i in range(5):
            product.categories.add(Category.objects.create(name=f"Category {i}", slug=f"category-{i}"))

        [row] = self.list_page(manager).context["products_with_data"]

        assert len(row["categories"].split(", ")) == 3

    def test_applies_the_stored_filters(self, manager, shop):
        apple = Product.objects.create(name="Apple Product", slug="apple-product")
        Product.objects.create(name="Banana Product", slug="banana-product")
        set_session(manager, **{"product-filters": {"name": "Apple"}})

        rows = self.list_page(manager).context["products_with_data"]

        assert [r["product"] for r in rows] == [apple]

    def test_the_stock_filter_shows_the_products_that_manage_their_stock_and_have_none_left(self, manager, shop):
        Product.objects.create(name="Empty", slug="empty", manage_stock_amount=True, stock_amount=0)
        Product.objects.create(name="Oversold", slug="oversold", manage_stock_amount=True, stock_amount=-2)
        Product.objects.create(name="Stocked", slug="stocked", manage_stock_amount=True, stock_amount=5)
        Product.objects.create(name="Unmanaged", slug="unmanaged", manage_stock_amount=False, stock_amount=0)
        # A product with variants is shown, once, when one of its variants is out of stock.
        shirt = Product.objects.create(name="Shirt", slug="shirt", sub_type=PRODUCT_WITH_VARIANTS)
        pants = Product.objects.create(name="Pants", slug="pants", sub_type=PRODUCT_WITH_VARIANTS)
        for parent, size, amount in [(shirt, "s", 0), (shirt, "m", 0), (shirt, "l", 3), (pants, "m", 2)]:
            Product.objects.create(
                name=f"{parent.name} {size}",
                slug=f"{parent.slug}-{size}",
                sub_type=VARIANT,
                parent=parent,
                manage_stock_amount=True,
                stock_amount=amount,
            )

        manager.post(reverse("lfs_apply_product_filters_list"), {"stock": "out"})
        response = self.list_page(manager)

        assert manager.session["product-filters"] == {"stock": "out"}
        assert sorted(r["product"].name for r in response.context["products_with_data"]) == [
            "Empty",
            "Oversold",
            "Shirt",
        ]
        assert '<option value="out" selected>' in response.content.decode()

    def test_shows_22_products_per_page_newest_first(self, manager, shop):
        now = timezone.now()
        for i in range(25):
            product = Product.objects.create(name=f"Product {i}", slug=f"product-{i}")
            Product.objects.filter(pk=product.pk).update(creation_date=now - timezone.timedelta(days=i))

        first = self.list_page(manager).context["products_with_data"]
        second = self.list_page(manager, "?page=2").context["products_with_data"]

        assert [r["product"].name for r in first] == [f"Product {i}" for i in range(22)]
        assert [r["product"].name for r in second] == ["Product 22", "Product 23", "Product 24"]

    def test_lists_no_variants(self, manager, variant_product):
        rows = self.list_page(manager).context["products_with_data"]

        assert [r["product"] for r in rows] == [variant_product.parent]

    def test_filter_form_shows_the_stored_filters(self, manager, shop):
        set_session(manager, **{"product-filters": {"name": "test name", "sku": "test sku", "status": "active"}})

        form = self.list_page(manager).context["filter_form"]

        assert (form.initial["name"], form.initial["sku"], form.initial["status"]) == (
            "test name",
            "test sku",
            "active",
        )
