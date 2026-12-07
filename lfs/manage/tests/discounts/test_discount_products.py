"""The Products tab of a discount, tested through real requests as a shop manager: the products offered to add
(search, category, only active ones, scrolling), the products of the discount (search, scrolling), and saving the
changes with the save pill. The products of a discount are a set that loads page by page, so the save pill sends only
the products added ("add") and removed ("remove"); products not sent stay as they are. A discount without products
applies to the whole cart, which the tab says while the list is or will be empty."""

import re

import pytest
from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from lfs.catalog.models import Category, Product
from lfs.catalog.settings import PRODUCT_WITH_VARIANTS, VARIANT
from lfs.discounts.models import Discount
from lfs.discounts.settings import DISCOUNT_TYPE_ABSOLUTE
from lfs.manage.product_lists import PAGE_SIZE

pytestmark = pytest.mark.django_db

WHOLE_CART = "Without products the discount applies to the whole cart."


@pytest.fixture
def summer(shop) -> Discount:
    """The discount whose Products tab is shown."""
    return Discount.objects.create(name="Summer", value=10.0, type=DISCOUNT_TYPE_ABSOLUTE, active=True)


def tab(discount: Discount) -> str:
    return reverse("lfs_manage_discount_products", kwargs={"id": discount.id})


def product(name: str, **kwargs: object) -> Product:
    """An active product, unless asked otherwise: the tab offers only active products by default."""
    kwargs.setdefault("active", True)
    return Product.objects.create(name=name, slug=name.lower().replace(" ", "-"), **kwargs)


def names(discount: Discount) -> list[str]:
    return sorted(discount.products.values_list("name", flat=True))


def save(client: Client, discount: Discount, add: list[object] = (), remove: list[object] = (), **kwargs: object):
    """Save the tab as the save pill does: the ids of the products added and removed."""
    return client.post(tab(discount), {"add": list(add), "remove": list(remove)}, **kwargs)


def rows(html: str, tbody: str) -> list[str]:
    """The ids of the product rows in the table body with the given id."""
    body = re.search(rf'<tbody id="{tbody}".*?</tbody>', html, re.S).group(0)
    return re.findall(r'<tr data-id="(\d+)"', body)


def whole_cart_hint(html: str) -> str:
    """The element of the hint that the discount applies to the whole cart."""
    return re.search(r"<[^>]*data-empty-hint[^>]*>", html).group(0)


class TestShown:
    def test_offers_the_products_not_in_the_discount_and_lists_those_in_it(self, manager, summer):
        lamp, chair = product("Lamp"), product("Chair")
        summer.products.add(lamp)

        html = manager.get(tab(summer)).content.decode()

        assert rows(html, "products-table") == [str(chair.id)]
        assert rows(html, "sortable-table") == [str(lamp.id)]

    def test_variants_are_offered(self, manager, summer):
        """The cart holds variants, so a discount can be limited to some of them."""
        lamp = product("Lamp", sub_type=PRODUCT_WITH_VARIANTS)
        red = product("Red", parent=lamp, sub_type=VARIANT)

        html = manager.get(tab(summer)).content.decode()

        assert rows(html, "products-table") == [str(lamp.id), str(red.id)]

    def test_offered_products_are_filtered_by_search_category_and_active(self, manager, summer):
        lights = Category.objects.create(name="Lights", slug="lights")
        desk_lamp, floor_lamp = product("Desk lamp"), product("Floor lamp")
        product("Old lamp", active=False)
        desk_lamp.categories.add(lights)

        def offered(**params: object) -> list[Product]:
            return list(manager.get(tab(summer), params).context["page"])

        assert offered(filter="lamp") == [desk_lamp, floor_lamp]
        assert offered(filter="lamp", discount_products_category_filter=lights.id) == [desk_lamp]
        assert len(offered(filter="lamp", discount_products_only_active="0")) == 3

    def test_the_products_of_the_discount_load_page_by_page_with_their_search(self, manager, summer):
        lamps = [product(f"Lamp {i:02}") for i in range(PAGE_SIZE + 1)]
        summer.products.add(*lamps, product("Chair"))

        first = manager.get(tab(summer), {"picked_filter": "lamp"}).content.decode()
        second = manager.get(tab(summer), {"picked_filter": "lamp", "picked_page": 2}).content.decode()

        assert rows(first, "sortable-table") == [str(p.id) for p in lamps[:PAGE_SIZE]]
        assert "?picked_page=2&amp;picked_filter=lamp&amp;keep-filters=1" in first
        assert rows(second, "sortable-table") == [str(lamps[-1].id)]

    def test_the_form_sends_nothing_until_a_product_is_moved(self, manager, summer):
        lamp, chair = product("Lamp"), product("Chair")
        summer.products.add(lamp)

        html = manager.get(tab(summer)).content.decode()

        assert re.search(rf'name="remove" value="{lamp.id}"', html)
        assert re.search(rf'name="add" value="{chair.id}"', html)
        assert not re.search(r'name="(add|remove)"[^>]*checked', html)

    def test_without_products_the_tab_says_the_discount_applies_to_the_whole_cart(self, manager, summer):
        html = manager.get(tab(summer)).content.decode()

        assert WHOLE_CART in html
        assert "hidden" not in whole_cart_hint(html)

    def test_with_products_the_hint_waits_for_the_last_one_to_be_removed(self, manager, summer):
        """The hint is hidden while the discount has products; product-lists.js shows it when the products of the
        discount (data-picked-total) minus those removed plus those added come to none. A search of the list does
        not change that count."""
        summer.products.add(product("Lamp"), product("Chair"))

        html = manager.get(tab(summer), {"picked_filter": "lamp"}).content.decode()

        assert WHOLE_CART in html
        assert "hidden" in whole_cart_hint(html)
        assert re.search(r'<form[^>]*data-picked-total="2"', html)

    def test_the_lists_need_the_same_queries_for_10_and_50_products(self, manager, summer):
        def queries(count: int) -> int:
            Product.objects.all().delete()
            for i in range(count):
                lamp = product(f"Lamp {i}", sub_type=PRODUCT_WITH_VARIANTS)
                summer.products.add(product(f"Red {i}", parent=lamp, sub_type=VARIANT))
                summer.products.add(product(f"Sofa {i}"))  # after the variants, which need a query of their own
            manager.get(tab(summer))  # fills the caches of the shop and the session
            with CaptureQueriesContext(connection) as captured:
                manager.get(tab(summer))
            return len(captured)

        assert queries(10) == queries(50)


class TestSave:
    def test_adds_products(self, manager, summer):
        lamp, chair, sofa = product("Lamp"), product("Chair"), product("Sofa")
        summer.products.add(lamp)

        response = save(manager, summer, add=[chair.id, sofa.id])

        assert names(summer) == ["Chair", "Lamp", "Sofa"]
        assert response["Location"] == tab(summer) + "?keep-filters=1"

    def test_removes_products(self, manager, summer):
        lamp, chair = product("Lamp"), product("Chair")
        summer.products.add(lamp, chair)

        save(manager, summer, remove=[lamp.id])

        assert names(summer) == ["Chair"]

    def test_adds_and_removes_in_one_save_and_tells_so(self, manager, summer):
        lamp, chair = product("Lamp"), product("Chair")
        summer.products.add(lamp)

        response = save(manager, summer, add=[chair.id], remove=[lamp.id], follow=True)

        assert names(summer) == ["Chair"]
        assert "The products of the discount have been saved." in response.content.decode()

    def test_removing_the_last_product_makes_the_discount_apply_to_the_whole_cart(self, manager, summer):
        lamp = product("Lamp")
        summer.products.add(lamp)

        response = save(manager, summer, remove=[lamp.id], follow=True)

        assert names(summer) == []
        assert "hidden" not in whole_cart_hint(response.content.decode())

    def test_products_not_sent_stay_as_they_are(self, manager, summer):
        """The list of the discount loads page by page: the products not loaded are not sent and must stay."""
        stored = [product(f"Lamp {i:02}") for i in range(PAGE_SIZE + 5)]
        summer.products.add(*stored)
        chair = product("Chair")

        save(manager, summer, add=[chair.id], remove=[stored[0].id])

        assert set(summer.products.all()) == {*stored[1:], chair}

    def test_saving_keeps_the_sidebar_search(self, manager, summer):
        response = manager.post(tab(summer) + "?q=sum", {"add": [product("Lamp").id]})

        assert response["Location"] == tab(summer) + "?keep-filters=1&q=sum"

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
    def test_invalid_unknown_or_repeated_ids_are_refused_as_a_whole(self, manager, summer, add, remove):
        lamp, chair, sofa = product("Lamp"), product("Chair"), product("Sofa")
        summer.products.add(lamp)
        ids = {"CHAIR": chair.id, "LAMP": lamp.id}

        response = save(
            manager, summer, add=[sofa.id, *(ids.get(i, i) for i in add)], remove=[ids.get(i, i) for i in remove]
        )

        assert response.status_code == 400
        assert names(summer) == ["Lamp"]

    def test_users_without_the_manage_permission_change_nothing(self, client, regular_user, summer):
        lamp = product("Lamp")
        client.force_login(regular_user)

        save(client, summer, add=[lamp.id])

        assert names(summer) == []
