"""The category management, tested through real requests as a shop manager: the tree and its search, saving the
data (including the image), the view settings, the products, SEO, portlets, viewing in the shop, and sorting the tree
by drag and drop. Levels of new categories are tested in test_category_level.py, deleting in
lfs/manage/tests/test_delete_views.py."""

import io
import os
import re

import pytest
from django.contrib.messages import get_messages
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from PIL import Image

from lfs.catalog.models import Category, Product, StaticBlock
from lfs.core.models import Shop
from lfs.core.utils import get_default_shop
from lfs.manufacturer.models import Manufacturer

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("media_root")]


def category(name: str, parent=None, position: int = 10) -> Category:
    level = parent.level + 1 if parent else 1
    return Category.objects.create(
        name=name, slug=name.lower().replace(" ", "-"), parent=parent, position=position, level=level
    )


def png() -> SimpleUploadedFile:
    """Return a small PNG upload."""
    buffer = io.BytesIO()
    Image.new("RGB", (4, 4), "red").save(buffer, "PNG")
    return SimpleUploadedFile("banner.png", buffer.getvalue(), content_type="image/png")


def messages_of(response) -> list[str]:
    """Return the messages the request added for the manager."""
    return [str(m) for m in get_messages(response.wsgi_request)]


def children_state(html: str, parent: Category) -> str:
    """Return "expanded" or "collapsed" for the list of the category's children in the sidebar."""
    after = html.split(f'id="category_{parent.id}"', 1)[1]
    classes = re.search(r'<ul class="level-\d+ (\w+)"', after).group(1)
    return classes


def tree(nodes) -> list:
    """Return the hierarchy of the navigation as nested (name, [children]) tuples."""
    return [(n.name, tree(n.children)) for n in nodes]


class TestStartAndTree:
    def test_shows_the_first_category(self, manager):
        lights = category("Lights")

        assert manager.get(reverse("lfs_manage_categories"))["Location"] == reverse(
            "lfs_manage_category", kwargs={"id": lights.id}
        )

    def test_starts_with_the_first_top_level_category_of_the_sidebar(self, manager):
        """Positions count among siblings, so a subcategory may have a lower one than the first top-level category."""
        lights = category("Lights", position=20)
        category("Lamps", parent=lights, position=10)
        # Same position as Lights: the sidebar then sorts by name.
        furniture = category("Furniture", position=20)

        assert manager.get(reverse("lfs_manage_categories"))["Location"] == reverse(
            "lfs_manage_category", kwargs={"id": furniture.id}
        )

    def test_without_categories_shows_the_empty_page(self, manager):
        assert manager.get(reverse("lfs_manage_categories"))["Location"] == reverse("lfs_manage_no_categories")

    def test_shows_the_tree_in_its_order_and_the_search_as_a_flat_list(self, manager):
        lights = category("Lights", position=10)
        category("Lamps", parent=lights)
        category("Furniture", position=20)
        url = reverse("lfs_manage_category", kwargs={"id": lights.id})

        full = manager.get(url).context
        found = manager.get(url, {"q": "lamp"}).context

        assert tree(full["hierarchical_categories"]) == [("Lights", [("Lamps", [])]), ("Furniture", [])]
        assert tree(found["hierarchical_categories"]) == [("Lamps", [])]
        assert all(u.endswith("?q=lamp") for _, u in found["tabs"])

    def test_the_tree_opens_collapsed_except_the_way_to_the_current_category(self, manager):
        """A long tree stays short; the manager still sees where the open category sits and what is below it."""
        lights = category("Lights", position=10)
        lamps = category("Lamps", parent=lights)
        category("Desk lamps", parent=lamps)
        furniture = category("Furniture", position=20)
        category("Chairs", parent=furniture)

        html = manager.get(reverse("lfs_manage_category", kwargs={"id": lamps.id})).content.decode()

        assert children_state(html, lights) == "expanded"
        assert children_state(html, lamps) == "expanded"
        assert children_state(html, furniture) == "collapsed"

    def test_marks_only_the_open_category_as_current(self, manager):
        lights = category("Lights")
        lamps = category("Lamps", parent=lights)

        html = manager.get(reverse("lfs_manage_category", kwargs={"id": lamps.id})).content.decode()

        assert re.findall(r'id="category_(\d+)"(?:(?!id="category_).)*?aria-current="page"', html, re.S) == [
            str(lamps.id)
        ]

    def test_search_results_stay_expanded(self, manager):
        """Collapsed results would hide the matches the manager searched for."""
        lights = category("Lights")
        lamps = category("Lamps", parent=lights)
        category("Lamp table", parent=lamps)
        other = category("Other")

        html = manager.get(reverse("lfs_manage_category", kwargs={"id": other.id}), {"q": "lamp"}).content.decode()

        assert children_state(html, lamps) == "expanded"


class TestCategory:
    def test_saves_the_data_and_the_image(self, manager):
        lights = category("Lights")
        url = reverse("lfs_manage_category", kwargs={"id": lights.id})

        response = manager.post(
            url, {"name": "Lighting", "slug": "lighting", "description": "All lamps", "image": png()}
        )

        lights.refresh_from_db()
        assert (lights.name, lights.slug, lights.description) == ("Lighting", "lighting", "All lamps")
        assert lights.image.name.endswith(".png")
        assert response["Location"] == url
        assert messages_of(response) == ["Category data has been saved."]

    def test_links_the_chosen_static_blocks_for_editing(self, manager):
        """Next to the select the manager opens the chosen block directly instead of searching it in the list."""
        intro = StaticBlock.objects.create(name="Intro", html="<p>Intro</p>")
        guide = StaticBlock.objects.create(name="Guide", html="<p>Guide</p>")
        lights = category("Lights")
        Category.objects.filter(pk=lights.pk).update(static_block_below=guide)

        url = reverse("lfs_manage_category", kwargs={"id": lights.id})
        html = manager.get(url).content.decode()

        # After saving the block the manager comes back to this category.
        assert f'href="{reverse("lfs_manage_static_block", kwargs={"id": guide.id})}?next={url}"' in html
        assert f'href="{reverse("lfs_manage_static_block", kwargs={"id": intro.id})}"' not in html

    def test_marks_the_static_block_selects_for_search_with_the_saved_block(self, manager):
        """The page turns these selects into searchable ones and shows a block's other users only while the saved
        block is chosen, so each select must say which block is saved."""
        guide = StaticBlock.objects.create(name="Guide", html="<p>Guide</p>")
        lights = category("Lights")
        Category.objects.filter(pk=lights.pk).update(static_block_below=guide)

        html = manager.get(reverse("lfs_manage_category", kwargs={"id": lights.id})).content.decode()

        above = re.search(r'<select name="static_block_above"[^>]*>', html).group(0)
        below = re.search(r'<select name="static_block_below"[^>]*>', html).group(0)
        assert " data-static-block-select" in above
        assert 'data-saved-value=""' in above
        assert " data-static-block-select" in below
        assert f'data-saved-value="{guide.id}"' in below

    def test_names_the_other_categories_that_use_the_chosen_static_block(self, manager):
        """A change to the block shows in these categories too, above or below their products."""
        guide = StaticBlock.objects.create(name="Guide", html="<p>Guide</p>")
        other = StaticBlock.objects.create(name="Other", html="<p>Other</p>")
        lights = category("Lights")
        lamps = category("Lamps")
        bulbs = category("Bulbs")
        cables = category("Cables")
        Category.objects.filter(pk__in=[lights.pk, lamps.pk]).update(static_block_below=guide)
        Category.objects.filter(pk=bulbs.pk).update(static_block_above=guide)
        Category.objects.filter(pk=cables.pk).update(static_block_below=other)

        html = manager.get(reverse("lfs_manage_category", kwargs={"id": lights.id})).content.decode()

        usage = re.search(r'id="id_static_block_below_helptext"[^>]*>(.*?)</div>', html, re.S).group(1)
        links = re.findall(r'<a href="([^"]+)">([^<]+)</a>', usage)
        assert links == [
            (reverse("lfs_manage_category", kwargs={"id": bulbs.id}), "Bulbs"),
            (reverse("lfs_manage_category", kwargs={"id": lamps.id}), "Lamps"),
        ]

    def test_names_the_products_and_the_start_page_that_use_the_chosen_static_block(self, manager):
        guide = StaticBlock.objects.create(name="Guide", html="<p>Guide</p>")
        lights = category("Lights")
        Category.objects.filter(pk=lights.pk).update(static_block_below=guide)
        lamp = Product.objects.create(name="Lamp", slug="lamp", static_block=guide)
        Shop.objects.filter(pk=get_default_shop().pk).update(static_block=guide)

        html = manager.get(reverse("lfs_manage_category", kwargs={"id": lights.id})).content.decode()

        usage = re.search(r'id="id_static_block_below_helptext"[^>]*>(.*?)</div>', html, re.S).group(1)
        assert re.findall(r'<a href="([^"]+)">([^<]+)</a>', usage) == [
            (reverse("lfs_manage_shop_data"), "Start page"),
            (reverse("lfs_manage_product_data", kwargs={"id": lamp.id}), "Lamp"),
        ]

    def test_says_nothing_when_no_other_category_uses_the_static_block(self, manager):
        guide = StaticBlock.objects.create(name="Guide", html="<p>Guide</p>")
        lights = category("Lights")
        Category.objects.filter(pk=lights.pk).update(static_block_below=guide)

        html = manager.get(reverse("lfs_manage_category", kwargs={"id": lights.id})).content.decode()

        assert 'id="id_static_block_below_helptext"' not in html
        assert 'id="id_static_block_above_helptext"' not in html

    def test_deleting_the_image_removes_it(self, manager):
        lights = category("Lights")
        url = reverse("lfs_manage_category", kwargs={"id": lights.id})
        data = {"name": "Lights", "slug": "lights"}
        manager.post(url, data | {"image": png()})
        path = Category.objects.get(pk=lights.pk).image.path

        manager.post(url, data | {"delete_image": "on"})

        assert not Category.objects.get(pk=lights.pk).image
        assert not os.path.exists(path)

    def test_saves_the_view_settings(self, manager):
        lights = category("Lights")
        url = reverse("lfs_manage_category_view", kwargs={"id": lights.id})

        Category.objects.filter(pk=lights.pk).update(show_all_products=True)

        response = manager.post(url, {"template": 1})  # "show all products" unchecked

        lights.refresh_from_db()
        assert (lights.template, lights.show_all_products) == (1, False)
        assert messages_of(response) == ["View data has been saved."]

    def test_saves_the_seo_data(self, manager):
        lights = category("Lights")

        manager.post(
            reverse("lfs_manage_category_seo", kwargs={"id": lights.id}),
            {"meta_title": "Lights", "meta_description": "Lamps", "meta_keywords": "lamp"},
        )

        lights.refresh_from_db()
        assert (lights.meta_title, lights.meta_description, lights.meta_keywords) == ("Lights", "Lamps", "lamp")

    def test_shows_the_portlets_tab(self, manager):
        response = manager.get(reverse("lfs_manage_category_portlets", kwargs={"id": category("Lights").id}))

        assert response.context["active_tab"] == "portlets" and response.context["portlets"]

    def test_view_opens_the_category_in_the_shop(self, manager):
        response = manager.get(reverse("lfs_manage_category_by_id", kwargs={"id": category("Lights").id}))

        assert response["Location"] == reverse("lfs_category", kwargs={"slug": "lights"})

    def test_adding_offers_the_parents_name(self, manager):
        lights = category("Lights")

        response = manager.get(reverse("lfs_manage_add_category", kwargs={"parent_id": lights.id}))

        assert response.context["parent_name"] == "Lights"


class TestProducts:
    def url(self, c: Category) -> str:
        return reverse("lfs_manage_category_products", kwargs={"id": c.id})

    def test_assigns_and_removes_the_checked_products(self, manager):
        lights = category("Lights")
        lamp, shade, chair = (Product.objects.create(name=n, slug=n.lower()) for n in ("Lamp", "Shade", "Chair"))

        manager.post(
            self.url(lights), {"assign_products": "1", f"product-{lamp.id}": "on", f"product-{shade.id}": "on"}
        )
        assert set(lights.products.all()) == {lamp, shade}

        response = manager.post(self.url(lights), {"remove_products": "1", f"product-{shade.id}": "on"})
        assert list(lights.products.all()) == [lamp]
        assert response["Location"] == self.url(lights)
        assert messages_of(response)[-1] == "Products have been removed."

    def test_offers_unassigned_products_filtered_by_name_category_and_manufacturer(self, manager):
        lights, furniture = category("Lights"), category("Furniture")
        acme = Manufacturer.objects.create(name="Acme", slug="acme")
        desk_lamp = Product.objects.create(name="Desk lamp", slug="desk-lamp", manufacturer=acme)
        floor_lamp = Product.objects.create(name="Floor lamp", slug="floor-lamp")
        desk_lamp.categories.add(furniture)
        floor_lamp.categories.add(furniture)
        assigned = Product.objects.create(name="Lamp in lights", slug="lamp-in-lights")
        assigned.categories.add(lights, furniture)

        def offered(**params):
            return list(manager.get(self.url(lights), params).context["page"].object_list)

        assert offered(filter="lamp", products_category_filter=furniture.id, products_manufacturer_filter=acme.id) == [
            desk_lamp
        ]
        assert offered(filter="lamp", products_manufacturer_filter="None") == [floor_lamp]


class TestSort:
    def test_stores_the_new_order_parents_and_levels(self, manager):
        lights, furniture = category("Lights", position=10), category("Furniture", position=20)
        lamps = category("Lamps", parent=lights)
        desk_lamps = category("Desk lamps", parent=lamps)
        data = f"category[{furniture.id}]=root&category[{lamps.id}]=root&category[{lights.id}]=root"

        response = manager.post(reverse("lfs_manage_sort_categories"), {"categories": data})

        # The message comes with the answer, as on a form page, and is not shown again on the next page.
        assert "The categories have been sorted." in response.content.decode()
        assert (
            "The categories have been sorted." not in manager.get(f"/manage/category/{lights.id}/data").content.decode()
        )
        assert list(Category.objects.filter(parent=None).order_by("position").values_list("name", flat=True)) == [
            "Furniture",
            "Lamps",
            "Lights",
        ]
        # Lamps moved to the top, so it and its child are one level higher.
        assert [Category.objects.get(pk=c.pk).level for c in (lamps, desk_lamps)] == [1, 2]

    def test_without_data_is_rejected(self, manager):
        response = manager.post(reverse("lfs_manage_sort_categories"))

        assert response.status_code == 400
        assert "sorted" not in response.content.decode()

    def test_an_error_while_sorting_is_not_reported_as_success(self, manager):
        """The error reaches Django's error handling and its log instead of an answer that looks fine."""
        with pytest.raises(ValueError):
            manager.post(reverse("lfs_manage_sort_categories"), {"categories": "category[lamps]=root"})


def test_the_products_tab_ignores_unknown_ids(manager):
    lights = category("Lights")
    url = reverse("lfs_manage_category_products", kwargs={"id": lights.id})

    for action in ("assign_products", "remove_products"):
        response = manager.post(url, {action: "1", "product-999999": "on", "product-x": "on"})
        assert response["Location"] == url
