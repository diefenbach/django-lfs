"""The Products tab of a category, tested through real requests as a shop manager: the products offered to add
(search, category, only active ones, scrolling), the products of the category (search, scrolling), and saving the
changes with the save pill. The category's products are a set that loads page by page, so the save pill sends only the
products added ("add") and removed ("remove"); products not sent stay as they are."""

import re

import pytest
from django.core.cache import cache
from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from lfs.catalog.models import Category, Product
from lfs.catalog.settings import PRODUCT_WITH_VARIANTS, VARIANT
from lfs.manage.product_lists import PAGE_SIZE

pytestmark = pytest.mark.django_db


@pytest.fixture
def lights(shop) -> Category:
    """The category whose Products tab is shown."""
    return Category.objects.create(name="Lights", slug="lights")


def tab(category: Category) -> str:
    return reverse("lfs_manage_category_products", kwargs={"id": category.id})


def product(name: str, **kwargs: object) -> Product:
    """An active product, unless asked otherwise: the tab offers only active products by default."""
    kwargs.setdefault("active", True)
    return Product.objects.create(name=name, slug=name.lower().replace(" ", "-"), **kwargs)


def names(category: Category) -> list[str]:
    return sorted(category.products.values_list("name", flat=True))


def save(client: Client, category: Category, add: list[object] = (), remove: list[object] = (), **kwargs: object):
    """Save the tab as the save pill does: the ids of the products added and removed."""
    return client.post(tab(category), {"add": list(add), "remove": list(remove)}, **kwargs)


def rows(html: str, tbody: str) -> list[str]:
    """The ids of the product rows in the table body with the given id."""
    body = re.search(rf'<tbody id="{tbody}".*?</tbody>', html, re.S).group(0)
    return re.findall(r'<tr data-id="(\d+)"', body)


class TestShown:
    def test_offers_the_products_not_in_the_category_and_lists_those_in_it(self, manager, lights):
        lamp, chair = product("Lamp"), product("Chair")
        lamp.categories.add(lights)

        html = manager.get(tab(lights)).content.decode()

        assert rows(html, "products-table") == [str(chair.id)]
        assert rows(html, "sortable-table") == [str(lamp.id)]

    def test_variants_can_be_offered_and_listed(self, manager, lights):
        """Variants could be put into categories before; the tab keeps that."""
        lamp = product("Lamp", sub_type=PRODUCT_WITH_VARIANTS)
        red = product("Red", parent=lamp, sub_type=VARIANT)
        blue = product("Blue", parent=lamp, sub_type=VARIANT)
        blue.categories.add(lights)

        html = manager.get(tab(lights)).content.decode()

        assert rows(html, "products-table") == [str(lamp.id), str(red.id)]
        assert rows(html, "sortable-table") == [str(blue.id)]

    def test_offered_products_are_filtered_by_search_category_and_active(self, manager, lights):
        furniture = Category.objects.create(name="Furniture", slug="furniture")
        desk_lamp, floor_lamp = product("Desk lamp"), product("Floor lamp")
        product("Old lamp", active=False)
        desk_lamp.categories.add(furniture)

        def offered(**params: object) -> list[Product]:
            return list(manager.get(tab(lights), params).context["page"])

        assert offered(filter="lamp") == [desk_lamp, floor_lamp]
        assert offered(filter="lamp", products_category_filter=furniture.id) == [desk_lamp]
        assert len(offered(filter="lamp", products_only_active="0")) == 3

    def test_the_products_of_the_category_can_be_searched(self, manager, lights):
        lamp, chair = product("Lamp", sku="L-1"), product("Chair")
        lights.products.add(lamp, chair)

        by_name = manager.get(tab(lights), {"picked_filter": "chai"}).content.decode()
        by_sku = manager.get(tab(lights), {"picked_filter": "l-1"}).content.decode()

        assert rows(by_name, "sortable-table") == [str(chair.id)]
        assert rows(by_sku, "sortable-table") == [str(lamp.id)]
        assert re.search(r'name="picked_filter"[^>]*value="chai"', by_name)

    def test_the_products_of_the_category_load_page_by_page_with_their_search(self, manager, lights):
        lamps = [product(f"Lamp {i:02}") for i in range(PAGE_SIZE + 1)]
        lights.products.add(*lamps, product("Chair"))

        first = manager.get(tab(lights), {"picked_filter": "lamp"}).content.decode()
        second = manager.get(tab(lights), {"picked_filter": "lamp", "picked_page": 2}).content.decode()

        assert rows(first, "sortable-table") == [str(p.id) for p in lamps[:PAGE_SIZE]]
        loader = re.search(
            r'<tr[^>]*hx-get="([^"]*)"[^>]*hx-trigger="intersect once"[^>]*hx-select="#sortable-table', first
        )
        assert loader.group(1).endswith("?picked_page=2&amp;picked_filter=lamp&amp;keep-filters=1")
        assert rows(second, "sortable-table") == [str(lamps[-1].id)]
        assert "#sortable-table > tr" not in second

    def test_loading_more_of_the_category_keeps_the_filters_of_the_offered_products(self, manager, lights):
        product("Lamp"), product("Chair")
        manager.get(tab(lights), {"filter": "lamp"})

        offered = manager.get(tab(lights), {"picked_page": 1, "keep-filters": "1"}).context["page"]

        assert [p.name for p in offered] == ["Lamp"]

    def test_the_form_sends_nothing_until_a_product_is_moved(self, manager, lights):
        """A row's checkbox is checked only when the row is moved (product-lists.js): stored rows would remove, offered
        rows add. So loading more rows of a list changes nothing that the save pill sends."""
        lamp, chair = product("Lamp"), product("Chair")
        lamp.categories.add(lights)

        html = manager.get(tab(lights)).content.decode()

        assert re.search(rf'name="remove" value="{lamp.id}"', html)
        assert re.search(rf'name="add" value="{chair.id}"', html)
        assert not re.search(r'name="(add|remove)"[^>]*checked', html)
        assert 'name="products"' not in html

    def test_the_lists_need_the_same_queries_for_10_and_50_products(self, manager, lights):
        def queries(count: int) -> int:
            Product.objects.all().delete()
            for i in range(count):
                lamp = product(f"Lamp {i}", sub_type=PRODUCT_WITH_VARIANTS)
                product(f"Red {i}", parent=lamp, sub_type=VARIANT).categories.add(lights)
                product(f"Sofa {i}").categories.add(lights)  # after the variants, which need a query of their own
            manager.get(tab(lights))  # fills the caches of the shop and the session
            with CaptureQueriesContext(connection) as captured:
                manager.get(tab(lights))
            return len(captured)

        assert queries(10) == queries(50)


class TestSave:
    def test_adds_products(self, manager, lights):
        lamp, chair, sofa = product("Lamp"), product("Chair"), product("Sofa")
        lamp.categories.add(lights)

        response = save(manager, lights, add=[chair.id, sofa.id])

        assert names(lights) == ["Chair", "Lamp", "Sofa"]
        assert response["Location"] == tab(lights) + "?keep-filters=1"

    def test_removes_products(self, manager, lights):
        lamp, chair = product("Lamp"), product("Chair")
        lights.products.add(lamp, chair)

        save(manager, lights, remove=[lamp.id])

        assert names(lights) == ["Chair"]

    def test_adds_and_removes_in_one_save_and_tells_so(self, manager, lights):
        lamp, chair = product("Lamp"), product("Chair")
        lamp.categories.add(lights)

        response = save(manager, lights, add=[chair.id], remove=[lamp.id], follow=True)

        assert names(lights) == ["Chair"]
        assert "The products of the category have been saved." in response.content.decode()

    def test_products_not_sent_stay_as_they_are(self, manager, lights):
        """The list of the category loads page by page: the products not loaded are not sent and must stay."""
        stored = [product(f"Lamp {i:02}") for i in range(PAGE_SIZE + 5)]
        lights.products.add(*stored)
        chair = product("Chair")

        save(manager, lights, add=[chair.id], remove=[stored[0].id])

        assert set(lights.products.all()) == {*stored[1:], chair}

    def test_variants_can_be_added(self, manager, lights):
        red = product("Red", parent=product("Lamp", sub_type=PRODUCT_WITH_VARIANTS), sub_type=VARIANT)

        save(manager, lights, add=[red.id])

        assert names(lights) == ["Red"]

    def test_saving_keeps_the_sidebar_search(self, manager, lights):
        response = manager.post(tab(lights) + "?q=lig", {"add": [product("Lamp").id]})

        assert response["Location"] == tab(lights) + "?keep-filters=1&q=lig"

    @pytest.mark.parametrize(
        "add, remove",
        [
            (["999999"], []),
            ([], ["999999"]),
            (["abc"], []),
            (["-1"], []),
            (["CHAIR", "CHAIR"], []),
            ([], ["LAMP", "LAMP"]),
            (["CHAIR"], ["CHAIR"]),
        ],
    )
    def test_invalid_unknown_or_repeated_ids_are_refused_as_a_whole(self, manager, lights, add, remove):
        lamp, chair, sofa = product("Lamp"), product("Chair"), product("Sofa")
        lamp.categories.add(lights)
        ids = {"CHAIR": chair.id, "LAMP": lamp.id}

        response = save(
            manager, lights, add=[sofa.id, *(ids.get(i, i) for i in add)], remove=[ids.get(i, i) for i in remove]
        )

        assert response.status_code == 400
        assert names(lights) == ["Lamp"]

    def test_users_without_the_manage_permission_change_nothing(self, client, regular_user, lights):
        lamp = product("Lamp")
        client.force_login(regular_user)

        save(client, lights, add=[lamp.id])

        assert names(lights) == []

    def test_the_shop_shows_the_changed_products_at_once(self, manager, lights):
        """The shop caches the products of a category; changes in the management must reach it without waiting."""
        lamp, chair = product("Lamp"), product("Chair")
        lamp.categories.add(lights)
        cache.clear()
        assert list(Category.objects.get(pk=lights.pk).get_products()) == [lamp]
        assert list(Category.objects.get(pk=lights.pk).get_all_products()) == [lamp]

        save(manager, lights, add=[chair.id], remove=[lamp.id])

        assert list(Category.objects.get(pk=lights.pk).get_products()) == [chair]
        assert list(Category.objects.get(pk=lights.pk).get_all_products()) == [chair]
