"""The product management pages, tested through real requests as a shop manager: what each tab stores, which
products it lists, where it redirects, and the messages the manager sees."""

import importlib.util
import io
import re
from urllib.parse import parse_qs, urlparse

import pytest
from django.contrib.messages import get_messages
from django.core.files.uploadedfile import SimpleUploadedFile
from django.http import HttpResponse
from django.test import Client
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone
from PIL import Image as PILImage

from lfs.catalog.models import (
    Category,
    Image,
    Product,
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
    PROPERTY_VALUE_TYPE_VARIANT,
    STANDARD_PRODUCT,
    VARIANT,
)
from lfs.catalog.stock import get_low_stock
from lfs.core.models import Shop
from lfs.manage.models import DashboardSettings
from lfs.manage.load_on_scroll import LIST_PAGE_SIZE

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

        assert "Base product" in content
        assert url("data", variant_product.parent) in content

    def test_standard_product_has_no_base_product_link(self, manager, product):
        assert "Base product" not in manager.get(url("data", product)).content.decode()

    def test_view_parameter_opens_the_product_in_the_shop(self, manager, product):
        response = manager.get(url("data", product) + "?view=1")

        assert response["Location"] == reverse("lfs_product", kwargs={"slug": product.slug})

    def test_delete_request_deletes_a_product_and_returns_to_the_products(self, manager, product):
        response = manager.delete(url("data", product))

        assert not Product.objects.filter(pk=product.pk).exists()
        assert response["Location"] == reverse("lfs_manage_products")

    def test_delete_request_deletes_the_variants_too(self, manager, product, variant_product):
        manager.delete(url("data", product))

        assert not Product.objects.filter(pk=variant_product.pk).exists()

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


def png(name: str) -> SimpleUploadedFile:
    """A small PNG image to upload."""
    buffer = io.BytesIO()
    PILImage.new("RGB", (4, 3), "red").save(buffer, format="PNG")
    return SimpleUploadedFile(name, buffer.getvalue(), content_type="image/png")


def posted_order(html: str) -> list[int]:
    """The ids the page's list sorted by hand sends as ``item``, in their order."""
    return [int(pk) for pk in re.findall(r'name="item" value="(\d+)"', html)]


class TestImagesTab:
    """The images are sorted by dragging their cards and saved with the save pill; deleting needs the confirmation."""

    @pytest.fixture
    def images(self, product) -> list[Image]:
        return [Image.objects.create(content=product, title=title, position=n * 10) for n, title in enumerate("abc", 1)]

    def stored(self, product) -> list[tuple[str, str, int]]:
        return list(product.images.values_list("title", "alt", "position"))

    def test_toggling_active_images(self, manager, product):
        response = manager.post(url("images", product), {"toggle_active_images": "1", "active_images": "1"})

        product.refresh_from_db()
        assert product.active_images is True
        assert messages_of(response) == ["Images have been saved."]

    def test_lists_the_images_in_their_stored_order(self, manager, product, images):
        images[0].position = 40
        images[0].save()

        html = manager.get(url("images", product)).content.decode()

        assert posted_order(html) == [images[1].id, images[2].id, images[0].id]

    def test_saving_stores_the_order_titles_and_alt_texts(self, manager, product, images):
        a, b, c = images

        response = manager.post(
            url("images", product),
            {"action": "update", "item": [c.id, a.id, b.id], f"title-{c.id}": "C", f"alt-{a.id}": "Red rose"},
        )

        assert self.stored(product) == [("C", "", 10), ("a", "Red rose", 20), ("b", "", 30)]
        assert messages_of(response) == ["Images have been saved."]

    def test_images_left_out_of_the_order_come_after_the_posted_ones(self, manager, product, images):
        """An image uploaded in another tab while the list was open is not in the posted order."""
        a, b, c = images

        manager.post(url("images", product), {"action": "update", "item": [c.id]})

        assert self.stored(product) == [("c", "", 10), ("a", "", 20), ("b", "", 30)]

    def test_marked_images_are_deleted_with_the_confirmation(self, manager, product, images):
        a, b, c = images

        response = manager.post(
            url("images", product),
            {"action": "update", "item": [a.id, b.id, c.id], f"delete-{b.id}": "1", "confirmed": "1"},
        )

        assert self.stored(product) == [("a", "", 10), ("c", "", 20)]
        assert messages_of(response) == ["Images have been saved."]

    def test_without_the_confirmation_nothing_is_deleted_or_saved(self, manager, product, images):
        a, b, c = images

        response = manager.post(
            url("images", product),
            {"action": "update", "item": [c.id, a.id, b.id], f"delete-{b.id}": "1", f"title-{a.id}": "A"},
        )

        assert self.stored(product) == [("a", "", 10), ("b", "", 20), ("c", "", 30)]
        assert messages_of(response) == ["Deleting files must be confirmed. Nothing has been saved."]

    def test_a_deleted_image_is_gone_from_the_product_images(self, manager, product, settings):
        settings.CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
        image = Image.objects.create(content=product, title="test.jpg", position=10)
        assert list(Product.objects.get(pk=product.pk).get_images()) == [image]

        manager.post(url("images", product), {"action": "update", f"delete-{image.id}": "1", "confirmed": "1"})

        assert list(Product.objects.get(pk=product.pk).get_images()) == []

    def test_images_of_other_products_and_malformed_ids_are_left_alone(self, manager, product, images):
        other = Image.objects.create(content=Product.objects.create(slug="other"), title="other", position=10)

        response = manager.post(
            url("images", product),
            {
                "action": "update",
                "item": ["abc", str(other.id), "", str(images[2].id)],
                f"delete-{other.id}": "1",
                f"title-{other.id}": "Hacked",
                "delete-abc": "1",
                "confirmed": "1",
            },
        )

        assert response.status_code == 200
        other.refresh_from_db()
        assert (other.title, other.position) == ("other", 10)
        assert self.stored(product) == [("c", "", 10), ("a", "", 20), ("b", "", 30)]

    def test_uploading_adds_the_images_after_the_others(self, manager, product, images, media_root):
        response = manager.post(url("images", product), {"files[]": [png("rose.png"), png("tulip.png")]})

        assert [title for title, _, _ in self.stored(product)] == ["a", "b", "c", "rose.png", "tulip.png"]
        assert [position for _, _, position in self.stored(product)] == [10, 20, 30, 40, 50]
        assert messages_of(response) == ["Images have been added."]

    def test_needs_the_permission_to_manage_the_shop(self, client, regular_user, product, images):
        client.force_login(regular_user)

        response = client.post(
            url("images", product), {"action": "update", f"delete-{images[0].id}": "1", "confirmed": "1"}
        )

        assert response.status_code in (302, 403)
        assert product.images.count() == 3


class TestAttachmentsTab:
    """The attachments are sorted by dragging their rows and saved with the save pill; deleting needs the
    confirmation."""

    @pytest.fixture
    def attachments(self, product) -> list[ProductAttachment]:
        return [
            ProductAttachment.objects.create(product=product, title=title, position=n * 10)
            for n, title in enumerate("ab", 1)
        ]

    def stored(self, product) -> list[tuple[str, str, int]]:
        return list(product.attachments.values_list("title", "description", "position"))

    def test_saving_stores_the_order_titles_and_descriptions(self, manager, product, attachments):
        a, b = attachments

        response = manager.post(
            url("attachments", product),
            {"action": "update", "item": [b.id, a.id], f"title-{a.id}": "x" * 110, f"description-{b.id}": "Sheet"},
        )

        # The title is cut to the 100 characters the field holds.
        assert self.stored(product) == [("b", "Sheet", 10), ("x" * 100, "", 20)]
        assert messages_of(response) == ["Attachments have been saved."]

    def test_lists_the_attachments_in_their_stored_order(self, manager, product, attachments):
        attachments[0].position = 30
        attachments[0].save()

        html = manager.get(url("attachments", product)).content.decode()

        assert posted_order(html) == [attachments[1].id, attachments[0].id]

    def test_marked_attachments_are_deleted_with_the_confirmation(self, manager, product, attachments):
        a, b = attachments

        manager.post(
            url("attachments", product),
            {"action": "update", "item": [a.id, b.id], f"delete-{a.id}": "1", "confirmed": "1"},
        )

        assert self.stored(product) == [("b", "", 10)]

    def test_without_the_confirmation_nothing_is_deleted_or_saved(self, manager, product, attachments):
        a, b = attachments

        response = manager.post(
            url("attachments", product), {"action": "update", "item": [b.id, a.id], f"delete-{a.id}": "1"}
        )

        assert self.stored(product) == [("a", "", 10), ("b", "", 20)]
        assert messages_of(response) == ["Deleting files must be confirmed. Nothing has been saved."]

    def test_attachments_of_other_products_are_left_alone(self, manager, product, attachments):
        other = ProductAttachment.objects.create(product=Product.objects.create(slug="other"), title="o", position=10)

        manager.post(
            url("attachments", product),
            {
                "action": "update",
                "item": [other.id],
                f"delete-{other.id}": "1",
                f"title-{other.id}": "x",
                "confirmed": "1",
            },
        )

        other.refresh_from_db()
        assert (other.title, other.position) == ("o", 10)

    def test_uploading_adds_the_attachments_titled_readably_after_their_names(
        self, manager, product, attachments, media_root
    ):
        response = manager.post(
            url("attachments", product), {"files[]": [SimpleUploadedFile("Data_sheet__rose.pdf", b"%PDF")]}
        )

        assert self.stored(product) == [("a", "", 10), ("b", "", 20), ("Data sheet rose", "", 30)]
        assert product.attachments.get(title="Data sheet rose").file.read() == b"%PDF"
        assert messages_of(response) == ["Attachments have been added."]

    def test_uploading_titles_long_names_in_full_up_to_100_characters(self, manager, product, media_root):
        name = "Leistungserklaerung_megawood_Barfussdiele_Classic_Plus_Dielen_und_Unterkonstruktion_2024"

        manager.post(url("attachments", product), {"files[]": [SimpleUploadedFile(f"{name}.pdf", b"%PDF")]})

        assert product.attachments.get().title == name.replace("_", " ")
        html = manager.get(url("attachments", product)).content.decode()
        assert 'maxlength="100"' in html

    def test_lists_each_attachment_with_its_name_as_a_link_and_its_fields(self, manager, product, media_root):
        attachment = ProductAttachment(product=product, title="Care")
        attachment.file.save("care.pdf", io.BytesIO(b"%PDF"), save=True)

        html = manager.get(url("attachments", product)).content.decode()

        assert f'href="{attachment.file.url}"' in html and ">care.pdf</a>" in html
        assert "PDF · 4\xa0bytes" in html
        assert f'<label class="form-label small mb-1" for="title-{attachment.id}">Title</label>' in html
        assert f'<label class="form-label small mb-1" for="description-{attachment.id}">Description</label>' in html

    def test_needs_the_permission_to_manage_the_shop(self, client, regular_user, product, attachments):
        client.force_login(regular_user)

        client.post(
            url("attachments", product), {"action": "update", f"delete-{attachments[0].id}": "1", "confirmed": "1"}
        )

        assert product.attachments.count() == 2


def local_property(product: Product, name: str, options: tuple[str, ...] = (), position: int = 1) -> Property:
    """Create a local select property ``name`` of ``product`` with ``options``, in this order."""
    prop = Property.objects.create(name=name, title=name, type=PROPERTY_SELECT_FIELD, local=True)
    ProductsPropertiesRelation.objects.create(product=product, property=prop, position=position)
    for i, option in enumerate(options):
        PropertyOption.objects.create(name=option, property=prop, position=i)
    return prop


def colour_group(product: Product, *options: str) -> tuple[PropertyGroup, Property]:
    """Give ``product`` a property group with the variant property "Colour" and its ``options``."""
    group = PropertyGroup.objects.create(name="Group")
    colour = Property.objects.create(name="Colour", title="Colour", type=PROPERTY_SELECT_FIELD, variants=True)
    group.properties.add(colour)
    for i, option in enumerate(options):
        PropertyOption.objects.create(name=option, property=colour, position=i)
    product.property_groups.add(group)
    return group, colour


def variant(product: Product, slug: str, position: int = 10, **fields) -> Product:
    """Create a variant of ``product``."""
    return Product.objects.create(
        slug=slug, parent=product, sub_type=VARIANT, variant_position=position, **{"name": slug, **fields}
    )


def new_rows(html: str) -> dict[str, str]:
    """Return the new variant rows of a preview answer: their options by row key."""
    return dict(re.findall(r'name="new_variant_options-(new-[0-9a-f]+)" value="([^"]+)"', html))


class TestVariantsTab:
    """Everything the tab changes is saved with action "save" (the save pill): orders, fields, new rows, and the
    removals, which need "confirmed". "Add variants" only previews the new rows (action "preview_variants")."""

    def save(self, manager, product: Product, data: dict) -> HttpResponse:
        return manager.post(url("variants", product), {"action": "save", **data})

    def preview(self, manager, product: Product, data: dict) -> HttpResponse:
        return manager.post(url("variants", product), {"action": "preview_variants", **data})

    def test_saving_stores_the_order_of_the_local_properties(self, manager, product):
        size = local_property(product, "Size", position=1)
        weight = local_property(product, "Weight", position=2)

        response = self.save(manager, product, {"local_property": [weight.id, size.id]})

        assert [d["property"] for d in product.get_local_properties()] == [weight, size]
        assert messages_of(response) == ["Variants have been saved."]

    def test_saving_stores_the_order_of_the_options(self, manager, product):
        size = local_property(product, "Size", ("S", "M", "L"))
        small, medium, large = size.options.all()

        self.save(
            manager, product, {"local_property": size.id, "local_property_option": [large.id, small.id, medium.id]}
        )

        assert [o.name for o in size.options.all()] == ["L", "S", "M"]

    def test_saving_stores_the_order_of_the_variants(self, manager, product):
        first, second, third = variant(product, "a", 10), variant(product, "b", 20), variant(product, "c", 30)

        self.save(manager, product, {"variant": [third.id, first.id, second.id]})

        assert list(product.variants.order_by("variant_position").values_list("slug", "variant_position")) == [
            ("c", 10),
            ("a", 20),
            ("b", 30),
        ]

    def test_saving_stores_the_data_of_the_variants_and_the_default_variant(self, manager, product):
        stored = variant(product, "variant", sku="VAR001")

        response = self.save(
            manager,
            product,
            {
                "variant": stored.id,
                f"variant-{stored.id}": "1",
                f"name-{stored.id}": "Updated Variant",
                f"sku-{stored.id}": "UPD001",
                f"price-{stored.id}": "15.0",
                f"active-{stored.id}": "1",
                f"active_price-{stored.id}": "1",
                f"active_sku-{stored.id}": "1",
                f"active_name-{stored.id}": "1",
                "default_variant": str(stored.id),
            },
        )

        stored.refresh_from_db()
        assert (stored.name, stored.sku, stored.price) == ("Updated Variant", "UPD001", 15.0)
        assert stored.active and stored.active_price and stored.active_sku and stored.active_name
        product.refresh_from_db()
        assert product.default_variant_id == stored.id
        assert messages_of(response) == ["Variants have been saved."]

    @pytest.mark.parametrize(
        "price, stored", [("12.345", "12.35"), ("-3", "3.00"), ("abc", "0.00"), ("nan", "0.00"), ("1e20", "0.00")]
    )
    def test_a_variant_price_is_stored_rounded_half_up_and_what_is_no_price_as_zero(
        self, manager, product, price, stored
    ):
        """Prices round half up to cents everywhere; a float went through Django's half-even rounding instead."""
        row = variant(product, "variant", 10)

        self.save(manager, product, {"variant": row.id, f"variant-{row.id}": "1", f"price-{row.id}": price})

        row.refresh_from_db()
        assert str(row.price) == stored

    def test_saving_none_removes_the_chosen_default_variant(self, manager, product):
        """The radio "None" in the column Default posts an empty value: the shop then shows the first deliverable
        variant again."""
        stored = variant(product, "variant", active=True)
        self.save(manager, product, {"variant": stored.id, "default_variant": str(stored.id)})
        product.refresh_from_db()
        assert product.default_variant_id == stored.id

        self.save(manager, product, {"variant": stored.id, "default_variant": ""})

        product.refresh_from_db()
        assert product.default_variant_id is None

    def test_none_is_offered_in_the_default_column_and_checked_without_a_default_variant(self, manager, product):
        stored = variant(product, "variant")
        none_radio = r'<input type="radio"[^>]*name="default_variant" value=""[^>]*>'

        unchosen = re.search(none_radio, manager.get(url("variants", product)).content.decode())
        product.default_variant = stored
        product.save()
        chosen = re.search(none_radio, manager.get(url("variants", product)).content.decode())

        assert "checked" in unchosen[0]
        assert "checked" not in chosen[0]

    @pytest.mark.parametrize("posted", ["unchanged", "unchecked", "new"])
    def test_saving_an_inactive_variant_as_default_variant_is_refused(self, manager, product, posted):
        """Bug: an inactive variant could be saved as default variant without a word. The shop would preselect it,
        though it cannot be bought. "unchanged": a stored inactive variant whose row is not posted; "unchecked": its
        row is posted with Active unchecked; "new": a new row without Active."""
        size = local_property(product, "Size", ("S",))
        stored = variant(product, "variant", active=posted == "new")
        key = "new-s" if posted == "new" else str(stored.id)
        data = {"variant": [stored.id, *([key] if posted == "new" else [])], "default_variant": key}
        data.update({f"variant-{stored.id}": "1", f"name-{stored.id}": "Changed"} if posted != "unchanged" else {})
        if posted == "new":
            data.update({f"variant-{key}": "1", f"new_variant_options-{key}": f"0|{size.id}|{size.options.get().id}"})

        response = self.save(manager, product, data)

        product.refresh_from_db()
        assert product.default_variant_id is None
        assert list(product.variants.values_list("name", flat=True)) == ["variant"]
        assert messages_of(response) == [
            "Only an active variant can be the default variant. Choose “Automatic” or an active variant. "
            "Nothing has been saved."
        ]

    def test_deactivating_the_default_variant_is_refused(self, manager, product):
        """The radio of a variant that is made inactive on the page is disabled, so it is not posted; the stored
        default variant would then be kept, inactive."""
        stored = variant(product, "variant", active=True)
        product.default_variant = stored
        product.save()

        response = self.save(manager, product, {"variant": stored.id, f"variant-{stored.id}": "1"})

        stored.refresh_from_db()
        assert stored.active
        assert "Nothing has been saved." in messages_of(response)[0]

    def test_only_active_variants_can_be_chosen_as_default_variant(self, manager, product):
        active, inactive = variant(product, "active", active=True), variant(product, "inactive", 20)

        html = manager.get(url("variants", product)).content.decode()

        radios = dict(re.findall(r'<input type="radio"[^>]*name="default_variant" value="(\d+)"([^>]*)>', html))
        assert "disabled" not in radios[str(active.id)]
        assert "disabled" in radios[str(inactive.id)]

    def test_the_own_value_checkboxes_say_what_they_do(self, manager, product):
        """Bug: the checkboxes before SKU, Name and Price had no label, so neither a mouse nor a screen reader user
        could tell that they switch between the variant's own value and the parent product's."""
        stored = variant(product, "variant")

        html = manager.get(url("variants", product)).content.decode()

        for field, label in (("sku", "SKU"), ("name", "name"), ("price", "price")):
            checkbox = re.search(rf'<input [^>]*name="active_{field}-{stored.id}"[^>]*>', html)[0]
            assert f'aria-label="Use own {label} (otherwise the parent product’s)"' in checkbox

    def test_the_property_column_shows_the_property_name_and_its_group_as_tooltip(self, manager, product):
        """Bug: the heading "[Group] Colour" crowded the table; the group only tells properties of the same name
        apart."""
        group, _colour = colour_group(product, "Red")
        variant(product, "variant")

        html = manager.get(url("variants", product)).content.decode()

        assert f'<th title="Property group: {group.name}">Colour</th>' in html

    def test_saving_stores_the_display_type_and_the_category_variant(self, manager, product):
        variant(product, "variant")

        self.save(manager, product, {"variants_display_type": "1", "category_variant": "-2"})

        product.refresh_from_db()
        assert (product.variants_display_type, product.category_variant) == (1, -2)

    def test_a_single_variant_can_no_longer_be_saved_as_category_variant(self, manager, product):
        """Bug: a variant's id was accepted, and category pages showed that variant even when it was inactive."""
        stored = variant(product, "variant")
        product.category_variant = -4
        product.save()

        self.save(manager, product, {"category_variant": str(stored.id)})

        product.refresh_from_db()
        assert product.category_variant == -4

    def test_the_tab_says_that_automatic_follows_the_category_variant(self, manager, product):
        """Without a fixed default variant the product page opens with the variant the category variant chooses; the
        tab said it preselected the first deliverable one."""
        variant(product, "variant")

        html = manager.get(url("variants", product)).content.decode()

        assert "the product page then opens with the variant that “Category variant” below chooses" in html
        assert '<label for="default-variant-none" title="Follows “Category variant”">Automatic</label>' in html
        help_id = re.search(r'<select[^>]*name="category_variant"[^>]*aria-describedby="([^"]+)"', html)[1]
        assert re.search(
            rf'id="{help_id}"[^>]*>Decides which variant category pages show and which one the product page opens '
            r"with.<",
            html,
        )

    def test_saving_creates_new_local_properties_and_options_in_the_order_shown(self, manager, product):
        size = local_property(product, "Size", ("M",))
        medium = size.options.get()

        self.save(
            manager,
            product,
            {
                "local_property": ["new-1", size.id],
                "new_property_name-new-1": " Colour ",
                "local_property_option": ["new-2", "new-3", "new-4", medium.id],
                "new_option_name-new-2": "Red",
                "new_option_property-new-2": "new-1",
                "new_option_name-new-3": "Blue",
                "new_option_property-new-3": "new-1",
                "new_option_name-new-4": "S",
                "new_option_property-new-4": size.id,
            },
        )

        colour, stored = [d["property"] for d in product.get_local_properties()]
        assert (colour.name, colour.title, colour.local, colour.filterable) == ("Colour", "Colour", True, False)
        assert [o.name for o in colour.options.all()] == ["Red", "Blue"]
        assert stored == size and [o.name for o in size.options.all()] == ["S", "M"]

    def test_saving_skips_new_properties_and_options_without_a_name(self, manager, product):
        size = local_property(product, "Size")

        self.save(
            manager,
            product,
            {
                "local_property": ["new-1", size.id],
                "new_property_name-new-1": "  ",
                "local_property_option": ["new-2", "new-3"],
                "new_option_name-new-2": "Red",
                "new_option_property-new-2": "new-1",
                "new_option_name-new-3": "",
                "new_option_property-new-3": size.id,
            },
        )

        assert [d["property"] for d in product.get_local_properties()] == [size]
        assert not PropertyOption.objects.exists()

    def test_preview_shows_the_new_variants_and_creates_nothing(self, manager, product):
        group, colour = colour_group(product, "Red", "Blue")
        red, blue = colour.options.all()

        response = self.preview(manager, product, {f"property_{group.id}_{colour.id}": "all"})

        html = response.content.decode()
        assert sorted(new_rows(html).values()) == sorted(
            [f"{group.id}|{colour.id}|{red.id}", f"{group.id}|{colour.id}|{blue.id}"]
        )
        assert f'value="{product.slug}-red"' in html and f'value="{product.sku}-2"' in html
        assert not product.variants.exists()

    def test_preview_proposes_a_unique_slug(self, manager, product):
        group, colour = colour_group(product, "Red")
        Product.objects.create(name="Taken", slug=f"{product.slug}-red")

        response = self.preview(manager, product, {f"property_{group.id}_{colour.id}": "all"})

        assert f'value="{product.slug}-red-1"' in response.content.decode()

    def test_preview_leaves_out_stored_and_staged_combinations(self, manager, product):
        size = local_property(product, "Size", ("S", "M", "L"))
        small, medium, large = size.options.all()
        stored = variant(product, "s")
        ProductPropertyValue.objects.create(
            product=stored, property=size, value=str(small.id), type=PROPERTY_VALUE_TYPE_VARIANT
        )

        response = self.preview(
            manager, product, {f"property_0_{size.id}": "all", "new_variant_options-new-x": f"0|{size.id}|{medium.id}"}
        )

        assert list(new_rows(response.content.decode()).values()) == [f"0|{size.id}|{large.id}"]

    def test_preview_says_so_when_nothing_is_new(self, manager, product):
        size = local_property(product, "Size", ("S",))

        response = self.preview(
            manager,
            product,
            {f"property_0_{size.id}": "all", "new_variant_options-new-x": f"0|{size.id}|{size.options.get().id}"},
        )

        assert "No variants have been added." in response.content.decode()
        assert response["HX-Retarget"] == "body"

    @pytest.mark.parametrize("option_id", ["abc", "999999"])
    def test_preview_with_an_invalid_option_shows_a_message(self, manager, product, option_id):
        size = local_property(product, "Size", ("S",))

        response = self.preview(manager, product, {f"property_0_{size.id}": option_id})

        assert "Invalid option." in response.content.decode()
        assert not new_rows(response.content.decode())

    def test_saving_creates_the_new_variants_in_the_order_shown_with_their_data(self, manager, product):
        size = local_property(product, "Size", ("S", "M"))
        s, m = size.options.all()
        stored = variant(product, "stored")
        data = {"variant": ["new-m", stored.id, "new-s"], "default_variant": "new-m"}
        for key, option in (("new-m", m), ("new-s", s)):
            data.update(
                {
                    f"variant-{key}": "1",
                    f"new_variant_options-{key}": f"0|{size.id}|{option.id}",
                    f"name-{key}": f"Size {option.name}",
                    f"sku-{key}": f"SKU-{option.name}",
                    f"price-{key}": "12.5",
                    f"active-{key}": "on",
                    f"property-{key}|0|{size.id}": str(option.id),
                }
            )

        self.save(manager, product, data)

        variants = list(product.variants.order_by("variant_position"))
        assert [(v.name, v.sku, v.price, v.active) for v in variants] == [
            ("Size M", "SKU-M", 12.5, True),
            ("stored", "", 0.0, False),
            ("Size S", "SKU-S", 12.5, True),
        ]
        assert [v.slug for v in variants] == [f"{product.slug}-m", "stored", f"{product.slug}-s"]
        assert ProductPropertyValue.objects.get(product=variants[0], type=PROPERTY_VALUE_TYPE_VARIANT).value == str(
            m.id
        )
        product.refresh_from_db()
        assert product.default_variant == variants[0]

    @pytest.mark.parametrize("options", ["abc", "0|abc|1", "0|{size}|999999", "0|{size}|{s},0|{size}|{m}", "{s}"])
    def test_saving_skips_new_variants_with_options_that_are_not_the_products(self, manager, product, options):
        size = local_property(product, "Size", ("S", "M"))
        s, m = size.options.all()

        response = self.save(
            manager,
            product,
            {
                "variant": "new-1",
                "variant-new-1": "1",
                "new_variant_options-new-1": options.format(size=size.id, s=s.id, m=m.id),
            },
        )

        assert response.status_code == 302
        assert not product.variants.exists()

    def test_saving_skips_a_new_variant_whose_options_a_variant_has_by_now(self, manager, product):
        size = local_property(product, "Size", ("S",))
        options = f"0|{size.id}|{size.options.get().id}"
        rows = {
            "variant": ["new-1", "new-2"],
            "new_variant_options-new-1": options,
            "new_variant_options-new-2": options,
        }

        self.save(manager, product, rows)

        assert product.variants.count() == 1

    def test_removals_without_the_confirmation_delete_and_save_nothing(self, manager, product):
        size = local_property(product, "Size", ("S", "M"))
        medium = size.options.get(name="M")
        weight = local_property(product, "Weight", position=2)
        stored = variant(product, "variant")

        response = self.save(
            manager,
            product,
            {
                "remove_variant": stored.id,
                "remove_local_property": weight.id,
                "remove_local_property_option": medium.id,
                "variant": stored.id,
                f"variant-{stored.id}": "1",
                f"name-{stored.id}": "Changed",
            },
        )

        assert Product.objects.filter(pk=stored.pk, name="variant").exists()
        assert Property.objects.filter(pk=weight.pk).exists() and PropertyOption.objects.filter(pk=medium.pk).exists()
        assert messages_of(response) == ["Removing must be confirmed. Nothing has been saved."]

    def test_confirmed_removals_delete_the_variants_properties_and_options(self, manager, product):
        size = local_property(product, "Size", ("S", "M"))
        medium = size.options.get(name="M")
        weight = local_property(product, "Weight", ("1 kg",), position=2)
        stored, kept = variant(product, "variant"), variant(product, "kept", 20)
        product.default_variant = stored
        product.save()

        self.save(
            manager,
            product,
            {
                "confirmed": "1",
                "remove_variant": stored.id,
                "remove_local_property": weight.id,
                "remove_local_property_option": medium.id,
            },
        )

        assert list(product.variants.all()) == [kept]
        assert [d["property"] for d in product.get_local_properties()] == [size]
        assert not Property.objects.filter(pk=weight.pk).exists()
        assert [o.name for o in size.options.all()] == ["S"]
        product.refresh_from_db()
        assert product.default_variant_id is None

    def test_needs_the_permission_to_manage_the_shop(self, client, regular_user, product):
        stored = variant(product, "variant")
        client.force_login(regular_user)

        response = client.post(
            url("variants", product), {"action": "save", "confirmed": "1", "remove_variant": stored.id}
        )

        assert response.status_code in (302, 403)
        assert Product.objects.filter(pk=stored.pk).exists()

    @pytest.mark.parametrize(
        "data",
        [
            {"variant": ["abc", "", "999999"], "variant-abc": "1", "name-abc": "x"},
            {"local_property": ["abc", "new-", "999999"], "local_property_option": ["abc", "new-x", "999999"]},
            {"remove_variant": "abc", "remove_local_property": "abc", "remove_local_property_option": "abc"},
            {"default_variant": "abc", "variants_display_type": "abc", "category_variant": "abc"},
        ],
    )
    def test_saving_malformed_input_changes_nothing(self, manager, product, data):
        size = local_property(product, "Size", ("S",))
        variant(product, "variant")

        response = self.save(manager, product, data)

        assert response.status_code == 302
        assert list(product.variants.values_list("name", "variant_position")) == [("variant", 10)]
        assert [d["property"] for d in product.get_local_properties()] == [size]
        assert [o.name for o in size.options.all()] == ["S"]

    @pytest.mark.parametrize("key", ["property-abc", "property-{variant}|{group}|abc", "property-{variant}|abc|{prop}"])
    def test_saving_skips_broken_property_keys(self, manager, product, key):
        group, colour = colour_group(product, "Red")
        stored = variant(product, "variant")

        response = self.save(
            manager,
            product,
            {key.format(variant=stored.id, group=group.id, prop=colour.id): str(colour.options.get().id)},
        )

        assert response.status_code == 302
        assert not ProductPropertyValue.objects.filter(product=stored).exists()

    def test_assigning_property_groups(self, manager, product):
        group = PropertyGroup.objects.create(name="Group")

        response = manager.post(
            url("variants", product), {"action": "update_property_groups", "selected-property-groups": [str(group.id)]}
        )

        assert group.products.filter(pk=product.pk).exists()
        assert messages_of(response) == ["Property groups have been saved."]

    def test_links_each_variant_to_its_management_and_shop_page(self, manager, product):
        stored = variant(product, "variant")

        content = manager.get(url("variants", product)).content.decode()

        assert url("data", stored) in content
        assert url("data", stored) + "?view=1" in content

    def test_variant_whose_option_is_gone_shows_no_option_selected(self, manager, product):
        group, colour = colour_group(product, "Red")
        stored = variant(product, "variant")
        ProductPropertyValue.objects.create(
            product=stored, property=colour, property_group=group, value="999999", type=PROPERTY_VALUE_TYPE_VARIANT
        )

        response = manager.get(url("variants", product))

        [row] = response.context["variants"]
        assert [o["selected"] for o in row["properties"][0]["options"]] == [False]


class TestDeleteProduct:
    def test_confirmation_page_names_the_product(self, manager, product):
        response = manager.get(reverse("lfs_manage_delete_product_confirm", kwargs={"id": product.id}))

        assert response.context["product"] == product

    def test_confirmation_page_shows_the_price_with_its_currency(self, manager, product):
        content = manager.get(reverse("lfs_manage_delete_product_confirm", kwargs={"id": product.id})).content.decode()

        assert "29.99 EUR" in content

    def test_confirmation_page_says_the_variants_are_deleted_as_well(self, manager, shop):
        parent, _ = with_variant()
        variant(parent, "second")

        content = manager.get(reverse("lfs_manage_delete_product_confirm", kwargs={"id": parent.id})).content.decode()

        assert "Its 2 variants will be deleted as well." in content

    def test_confirmation_page_of_a_product_without_variants_mentions_none(self, manager, product):
        content = manager.get(reverse("lfs_manage_delete_product_confirm", kwargs={"id": product.id})).content.decode()

        assert "will be deleted as well" not in content

    def test_deleting_a_product_deletes_its_variants(self, manager, product, shop):
        parent, own = with_variant()
        other = variant(product, "other-variant")

        manager.post(reverse("lfs_manage_delete_product", kwargs={"id": parent.id}))

        assert not Product.objects.filter(pk__in=[parent.pk, own.pk]).exists()
        assert Product.objects.filter(pk=other.pk, parent=product).exists()

    def test_deleting_a_product_deletes_the_images_of_its_variants(self, manager, shop):
        parent, own = with_variant()
        Image.objects.create(content=own, title="Variant image")

        manager.post(reverse("lfs_manage_delete_product", kwargs={"id": parent.id}))

        assert not Image.objects.filter(title="Variant image").exists()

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


def product_count(html: str) -> str:
    """Return the number the pill beside the search field of the product list shows."""
    pill = re.search(r'id="product-count".*?data-list-count>(.*?)</span>\s*</span>', html, re.S).group(1)
    return re.sub(r"<[^>]+>|Count:", "", pill).strip()


class TestProductCount:
    """The pill beside the search field shows how many products the list holds for the search and the filters,
    counting the products not loaded yet but not the variants (the list shows them only under an opened product)."""

    def test_counts_the_products_beyond_the_first_page(self, manager, shop):
        products = many_products(60)

        assert product_count(manager.get(url("data", products[0])).content.decode()) == "60"

    def test_does_not_count_variants(self, manager, shop):
        parent, variant = with_variant()
        Product.objects.create(name="Apron", slug="apron")

        assert product_count(manager.get(url("data", variant)).content.decode()) == "2"

    def test_counts_only_the_products_matching_the_search_and_the_stored_filters(self, manager, shop):
        apple = Product.objects.create(name="Apple Standard", slug="apple-standard", sub_type=STANDARD_PRODUCT)
        Product.objects.create(name="Apple Pie", slug="apple-pie", sub_type=STANDARD_PRODUCT)
        Product.objects.create(name="Banana Standard", slug="banana-standard", sub_type=STANDARD_PRODUCT)
        Product.objects.create(name="Apple Configurable", slug="apple-configurable", sub_type=CONFIGURABLE_PRODUCT)
        set_session(manager, **{"product-page-filters": {"sub_type": STANDARD_PRODUCT}})

        assert product_count(manager.get(url("data", apple) + "?q=Apple").content.decode()) == "2"

    def test_counts_the_products_with_low_stock_when_filtered_by_them(self, manager, product):
        for n in range(3):
            Product.objects.create(
                name=f"Low {n}", slug=f"low-{n}", active=True, manage_stock_amount=True, stock_amount=n + 1
            )
        set_session(manager, **{"product-page-filters": {"stock": "low"}})

        assert product_count(manager.get(url("data", product)).content.decode()) == "3"

    def test_shows_zero_when_nothing_matches(self, manager, product):
        assert product_count(manager.get(url("data", product) + "?q=nothing-like-this").content.decode()) == "0"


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

    def test_the_stock_filter_shows_the_active_products_that_manage_their_stock_and_have_none_left(self, manager, shop):
        for name, amount, managed, active in [
            ("Empty", 0, True, True),
            ("Oversold", -2, True, True),
            ("Stocked", 5, True, True),
            ("Unmanaged", 0, False, True),
            ("Inactive", 0, True, False),  # not offered, so not missing in the shop either
        ]:
            Product.objects.create(
                name=name, slug=name.lower(), manage_stock_amount=managed, stock_amount=amount, active=active
            )
        # A product with variants is shown, once, when one of its variants is out of stock, and only while active.
        shirt = Product.objects.create(name="Shirt", slug="shirt", sub_type=PRODUCT_WITH_VARIANTS, active=True)
        pants = Product.objects.create(name="Pants", slug="pants", sub_type=PRODUCT_WITH_VARIANTS, active=True)
        coat = Product.objects.create(name="Coat", slug="coat", sub_type=PRODUCT_WITH_VARIANTS, active=False)
        for parent, size, amount in [
            (shirt, "s", 0),
            (shirt, "m", 0),
            (shirt, "l", 3),
            (pants, "m", 2),
            (coat, "s", 0),
        ]:
            Product.objects.create(
                name=f"{parent.name} {size}",
                slug=f"{parent.slug}-{size}",
                sub_type=VARIANT,
                parent=parent,
                active=True,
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

    def test_the_low_stock_filter_shows_the_products_of_the_dashboard_tile_low_stock(self, manager, admin_user, shop):
        """The filter takes the threshold the manager set at the tile and lists what the tile lists, a product with
        variants once for its variants."""
        DashboardSettings.objects.create(user=admin_user, low_stock_threshold=3)
        stock = {"active": True, "manage_stock_amount": True}
        Product.objects.create(name="Low", slug="low", stock_amount=1, **stock)
        Product.objects.create(name="At Threshold", slug="at-threshold", stock_amount=3, **stock)
        Product.objects.create(name="Above", slug="above", stock_amount=4, **stock)
        Product.objects.create(name="Empty", slug="empty", stock_amount=0, **stock)
        Product.objects.create(name="Unmanaged", slug="unmanaged", stock_amount=1, active=True)
        Product.objects.create(name="Inactive", slug="inactive", stock_amount=1, manage_stock_amount=True)
        shirt = Product.objects.create(name="Shirt", slug="shirt", sub_type=PRODUCT_WITH_VARIANTS, **stock)
        # The stock of a product with variants is that of its variants: its own amount does not count.
        pants = Product.objects.create(
            name="Pants", slug="pants", sub_type=PRODUCT_WITH_VARIANTS, stock_amount=1, **stock
        )
        for parent, size, amount in [(shirt, "s", 1), (shirt, "m", 2), (pants, "m", 9)]:
            Product.objects.create(
                name=f"{parent.name} {size}", slug=f"{parent.slug}-{size}", sub_type=VARIANT, parent=parent,
                stock_amount=amount, **stock,
            )  # fmt: skip

        manager.post(reverse("lfs_apply_product_filters_list"), {"stock": "low"})
        response = self.list_page(manager)

        assert manager.session["product-filters"] == {"stock": "low"}
        listed = sorted(r["product"].name for r in response.context["products_with_data"])
        assert listed == ["At Threshold", "Low", "Shirt"]
        tile = get_low_stock(3)
        tile_products = Product.objects.filter(pk__in=[p["product_id"] for p in tile])
        assert sorted({(p.parent or p).name for p in tile_products}) == listed
        assert '<option value="low" selected>' in response.content.decode()

    def test_the_low_stock_filter_follows_a_changed_threshold(self, manager, admin_user, shop):
        Product.objects.create(name="Seven", slug="seven", active=True, manage_stock_amount=True, stock_amount=7)
        set_session(manager, **{"product-filters": {"stock": "low"}})
        assert self.list_page(manager).context["products_with_data"] == []  # above the default threshold 5

        DashboardSettings.objects.create(user=admin_user, low_stock_threshold=7)

        assert [r["product"].name for r in self.list_page(manager).context["products_with_data"]] == ["Seven"]

    def test_shows_a_list_page_of_products_per_page_newest_first(self, manager, shop):
        now = timezone.now()
        for i in range(LIST_PAGE_SIZE + 3):
            product = Product.objects.create(name=f"Product {i}", slug=f"product-{i}")
            Product.objects.filter(pk=product.pk).update(creation_date=now - timezone.timedelta(days=i))

        first = self.list_page(manager).context["products_with_data"]
        second = self.list_page(manager, "?page=2").context["products_with_data"]

        assert [r["product"].name for r in first] == [f"Product {i}" for i in range(LIST_PAGE_SIZE)]
        assert [r["product"].name for r in second] == [f"Product {LIST_PAGE_SIZE + i}" for i in range(3)]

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

    def test_names_the_column_of_the_product_type_like_the_field_in_german(self, manager, product, settings):
        """The column shows the product type; German calls it "Produktart" like the product's field and the list's
        filter, not "Typ"."""
        settings.LANGUAGE_CODE = "de"

        header = self.list_page(manager).content.decode().split("<thead>")[1].split("</thead>")[0]

        assert "<th>Produktart</th>" in header
        assert "<th>Typ</th>" not in header
