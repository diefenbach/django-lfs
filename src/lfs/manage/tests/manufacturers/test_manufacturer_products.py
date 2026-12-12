"""The Products tab of a manufacturer, tested through real requests as a shop manager: the products offered to add
(search, category, only active ones, scrolling; each shows the manufacturer it has now), the products of the
manufacturer (search, scrolling), and saving the changes with the save pill. A product has at most one manufacturer:
adding moves it here, removing leaves it without one. Moving a product from another manufacturer must be confirmed
(the save pill asks in a modal, ManufacturerProductsMoveConfirmView, and sends "confirmed"). The list loads page by
page, so the save pill sends only the products added ("add") and removed ("remove"); products not sent stay as they
are."""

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
from lfs.manufacturer.models import Manufacturer

pytestmark = pytest.mark.django_db


@pytest.fixture
def acme(shop) -> Manufacturer:
    """The manufacturer whose Products tab is shown."""
    return Manufacturer.objects.create(name="Acme", slug="acme")


@pytest.fixture
def other(shop) -> Manufacturer:
    return Manufacturer.objects.create(name="Other Works", slug="other-works")


def tab(manufacturer: Manufacturer) -> str:
    return reverse("lfs_manage_manufacturer_products", kwargs={"id": manufacturer.id})


def product(name: str, **kwargs: object) -> Product:
    """An active product, unless asked otherwise: the tab offers only active products by default."""
    kwargs.setdefault("active", True)
    return Product.objects.create(name=name, slug=name.lower().replace(" ", "-"), **kwargs)


def names(manufacturer: Manufacturer | None) -> list[str]:
    return sorted(Product.objects.filter(manufacturer=manufacturer).values_list("name", flat=True))


def save(
    client: Client,
    manufacturer: Manufacturer,
    add: list[object] = (),
    remove: list[object] = (),
    confirmed: bool = False,
    **kwargs: object,
):
    """Save the tab as the save pill does: the ids of the products added and removed, and "confirmed" when the
    manager confirmed moving products from another manufacturer."""
    data = {"add": list(add), "remove": list(remove)}
    if confirmed:
        data["confirmed"] = "1"
    return client.post(tab(manufacturer), data, **kwargs)


def confirmation(client: Client, manufacturer: Manufacturer, *products: Product) -> str:
    """The content of the modal that asks to confirm moving the given products added to the manufacturer."""
    url = reverse("lfs_manage_manufacturer_products_move_confirm", kwargs={"id": manufacturer.id})
    return client.get(url, {"product": [p.id for p in products]}).content.decode()


def rows(html: str, tbody: str) -> list[str]:
    """The ids of the product rows in the table body with the given id."""
    body = re.search(rf'<tbody id="{tbody}".*?</tbody>', html, re.S).group(0)
    return re.findall(r'<tr data-id="(\d+)"', body)


class TestShown:
    def test_offers_the_products_of_others_and_lists_those_of_the_manufacturer(self, manager, acme, other):
        lamp, chair, sofa = product("Lamp", manufacturer=acme), product("Chair"), product("Sofa", manufacturer=other)

        html = manager.get(tab(acme)).content.decode()

        assert rows(html, "products-table") == [str(chair.id), str(sofa.id)]
        assert rows(html, "sortable-table") == [str(lamp.id)]

    def test_offered_products_show_the_manufacturer_they_have_now(self, manager, acme, other):
        sofa = product("Sofa", manufacturer=other)
        product("Lamp", manufacturer=acme)

        html = manager.get(tab(acme)).content.decode()

        sofa_row = re.search(rf'<tr data-id="{sofa.id}".*?</tr>', html, re.S).group(0)
        assert "Other Works" in sofa_row
        assert "Acme" not in re.search(r'<tbody id="sortable-table".*?</tbody>', html, re.S).group(0)

    def test_variants_are_not_offered(self, manager, acme):
        """The shop shows a variant with the manufacturer of its product."""
        lamp = product("Lamp", sub_type=PRODUCT_WITH_VARIANTS)
        product("Red", parent=lamp, sub_type=VARIANT)

        html = manager.get(tab(acme)).content.decode()

        assert rows(html, "products-table") == [str(lamp.id)]

    def test_offered_products_are_filtered_by_search_category_and_active(self, manager, acme):
        lights = Category.objects.create(name="Lights", slug="lights")
        desk_lamp, floor_lamp = product("Desk lamp"), product("Floor lamp")
        product("Old lamp", active=False)
        desk_lamp.categories.add(lights)

        def offered(**params: object) -> list[Product]:
            return list(manager.get(tab(acme), params).context["page"])

        assert offered(filter="lamp") == [desk_lamp, floor_lamp]
        assert offered(filter="lamp", manufacturer_products_category_filter=lights.id) == [desk_lamp]
        assert len(offered(filter="lamp", manufacturer_products_only_active="0")) == 3

    def test_the_products_of_the_manufacturer_load_page_by_page_with_their_search(self, manager, acme):
        lamps = [product(f"Lamp {i:02}", manufacturer=acme) for i in range(PAGE_SIZE + 1)]
        product("Chair", manufacturer=acme)

        first = manager.get(tab(acme), {"picked_filter": "lamp"}).content.decode()
        second = manager.get(tab(acme), {"picked_filter": "lamp", "picked_page": 2}).content.decode()

        assert rows(first, "sortable-table") == [str(p.id) for p in lamps[:PAGE_SIZE]]
        assert "?picked_page=2&amp;picked_filter=lamp&amp;keep-filters=1" in first
        assert rows(second, "sortable-table") == [str(lamps[-1].id)]

    def test_the_form_sends_nothing_until_a_product_is_moved(self, manager, acme):
        lamp, chair = product("Lamp", manufacturer=acme), product("Chair")

        html = manager.get(tab(acme)).content.decode()

        assert re.search(rf'name="remove" value="{lamp.id}"', html)
        assert re.search(rf'name="add" value="{chair.id}"', html)
        assert not re.search(r'<input[^>]*name="(add|remove)"[^>]*checked', html)

    def test_the_lists_need_the_same_queries_for_10_and_50_products(self, manager, acme, other):
        def queries(count: int) -> int:
            Product.objects.all().delete()
            for i in range(count):
                product(f"Chair {i}", manufacturer=other)
                product(f"Lamp {i}", manufacturer=acme)
            manager.get(tab(acme))  # fills the caches of the shop and the session
            with CaptureQueriesContext(connection) as captured:
                manager.get(tab(acme))
            return len(captured)

        assert queries(10) == queries(50)


class TestSave:
    def test_adds_products(self, manager, acme):
        product("Lamp", manufacturer=acme)
        chair, sofa = product("Chair"), product("Sofa")

        response = save(manager, acme, add=[chair.id, sofa.id])

        assert names(acme) == ["Chair", "Lamp", "Sofa"]
        assert response["Location"] == tab(acme) + "?keep-filters=1"

    def test_adding_a_product_of_another_manufacturer_moves_it_when_confirmed(self, manager, acme, other):
        sofa = product("Sofa", manufacturer=other)
        product("Table", manufacturer=other)

        save(manager, acme, add=[sofa.id], confirmed=True)

        assert names(acme) == ["Sofa"]
        assert names(other) == ["Table"]

    def test_moving_a_product_from_another_manufacturer_without_confirmation_is_refused(self, manager, acme, other):
        sofa, chair = product("Sofa", manufacturer=other), product("Chair")
        lamp = product("Lamp", manufacturer=acme)

        response = save(manager, acme, add=[chair.id, sofa.id], remove=[lamp.id])

        assert response.status_code == 400
        assert names(acme) == ["Lamp"]
        assert names(other) == ["Sofa"]

    def test_adding_products_without_manufacturer_needs_no_confirmation(self, manager, acme):
        chair = product("Chair")

        response = save(manager, acme, add=[chair.id])

        assert response.status_code == 302
        assert names(acme) == ["Chair"]

    def test_removing_leaves_the_products_without_manufacturer(self, manager, acme):
        lamp = product("Lamp", manufacturer=acme)
        product("Chair", manufacturer=acme)

        save(manager, acme, remove=[lamp.id])

        assert names(acme) == ["Chair"]
        assert names(None) == ["Lamp"]

    def test_adds_and_removes_in_one_save_and_tells_so(self, manager, acme):
        lamp, chair = product("Lamp", manufacturer=acme), product("Chair")

        response = save(manager, acme, add=[chair.id], remove=[lamp.id], follow=True)

        assert names(acme) == ["Chair"]
        assert "The products of the manufacturer have been saved." in response.content.decode()

    def test_products_not_sent_stay_as_they_are(self, manager, acme):
        """The list loads page by page: the products not loaded are not sent and must stay."""
        stored = [product(f"Lamp {i:02}", manufacturer=acme) for i in range(PAGE_SIZE + 5)]
        chair = product("Chair")

        save(manager, acme, add=[chair.id], remove=[stored[0].id])

        assert set(Product.objects.filter(manufacturer=acme)) == {*stored[1:], chair}

    def test_saving_keeps_the_sidebar_search(self, manager, acme):
        response = manager.post(tab(acme) + "?q=ac", {"add": [product("Lamp").id]})

        assert response["Location"] == tab(acme) + "?keep-filters=1&q=ac"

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
            ([], ["SOFA"]),  # of another manufacturer
            ([], ["CHAIR"]),  # of none
            (["RED"], []),  # a variant
        ],
    )
    def test_invalid_unknown_or_repeated_ids_are_refused_as_a_whole(self, manager, acme, other, add, remove):
        lamp, chair = product("Lamp", manufacturer=acme), product("Chair")
        sofa, table = product("Sofa", manufacturer=other), product("Table", sub_type=PRODUCT_WITH_VARIANTS)
        red = product("Red", parent=table, sub_type=VARIANT)
        ids = {"CHAIR": chair.id, "LAMP": lamp.id, "SOFA": sofa.id, "RED": red.id}

        response = save(
            manager, acme, add=[table.id, *(ids.get(i, i) for i in add)], remove=[ids.get(i, i) for i in remove]
        )

        assert response.status_code == 400
        assert names(acme) == ["Lamp"]
        assert names(other) == ["Sofa"]

    def test_users_without_the_manage_permission_change_nothing(self, client, regular_user, acme):
        lamp = product("Lamp")
        client.force_login(regular_user)

        save(client, acme, add=[lamp.id])

        assert names(acme) == []

    def test_the_shop_shows_a_moved_product_at_once_at_both_manufacturers(self, manager, acme, other):
        """The shop caches the products of a manufacturer; changes in the management must reach it without waiting."""
        chair = product("Chair", manufacturer=other)
        cache.clear()
        assert list(Manufacturer.objects.get(pk=acme.pk).get_all_products()) == []
        assert list(Manufacturer.objects.get(pk=other.pk).get_all_products()) == [chair]

        save(manager, acme, add=[chair.id], confirmed=True)

        assert list(Manufacturer.objects.get(pk=acme.pk).get_all_products()) == [chair]
        assert list(Manufacturer.objects.get(pk=other.pk).get_all_products()) == []

    def test_the_shop_shows_a_removed_product_at_once(self, manager, acme):
        lamp = product("Lamp", manufacturer=acme)
        cache.clear()
        assert list(Manufacturer.objects.get(pk=acme.pk).get_all_products()) == [lamp]

        save(manager, acme, remove=[lamp.id])

        assert list(Manufacturer.objects.get(pk=acme.pk).get_all_products()) == []


class TestMoveConfirmation:
    def test_lists_the_products_of_other_manufacturers_with_their_manufacturer(self, manager, acme, other):
        sofa, chair = product("Sofa", manufacturer=other), product("Chair")

        html = confirmation(manager, acme, sofa, chair)

        assert "Products change their manufacturer" in html
        assert re.search(r"<li>\s*<strong>Sofa</strong>.*?Other Works\s*</li>", html, re.S)
        assert "Chair" not in html
        assert 'name="confirmed"' in html and 'form="product-list-form"' in html

    def test_users_without_the_manage_permission_see_nothing(self, client, regular_user, acme, other):
        sofa = product("Sofa", manufacturer=other)
        client.force_login(regular_user)

        assert "Sofa" not in confirmation(client, acme, sofa)
