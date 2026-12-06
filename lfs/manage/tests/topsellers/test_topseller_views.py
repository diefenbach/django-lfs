"""The topseller management, tested through real requests as a shop manager: the list of topsellers and of the
products that can be added (search, category, paging), adding, removing and sorting."""

import json

import pytest
from django.urls import reverse

from lfs.catalog.models import Category, Product
from lfs.catalog.settings import PRODUCT_WITH_VARIANTS, VARIANT
from lfs.marketing.models import Topseller

pytestmark = pytest.mark.django_db

PAGE = reverse("lfs_manage_topseller")


def product(name: str, **kwargs) -> Product:
    return Product.objects.create(name=name, slug=name.lower().replace(" ", "-"), **kwargs)


def entries() -> list[tuple[str, int]]:
    """Return the topsellers as (product name, position)."""
    return list(Topseller.objects.order_by("position").values_list("product__name", "position"))


class TestList:
    def test_offers_the_products_that_are_not_yet_topsellers(self, manager):
        lamp, chair = product("Lamp"), product("Chair")
        Topseller.objects.create(product=lamp)

        context = manager.get(PAGE).context

        assert [e.product for e in context["topseller"]] == [lamp]
        assert list(context["page"]) == [chair]

    def test_search_finds_by_name_sku_and_a_variants_inherited_name_or_sku(self, manager):
        lamp = product("Lamp", sku="L-1", sub_type=PRODUCT_WITH_VARIANTS)
        red = product("Red", parent=lamp, sub_type=VARIANT, active_name=False, active_sku=False)
        by_sku = product("Something", sku="lamp-2")
        product("Chair")

        page = manager.get(PAGE, {"filter": "lamp"}).context["page"]
        by_parent_sku = manager.get(PAGE, {"filter": "L-1"}).context["page"]

        assert set(page) == {lamp, red, by_sku}
        assert set(by_parent_sku) == {lamp, red}

    def test_filters_by_a_category_with_its_subcategories_or_by_no_category(self, manager):
        lights = Category.objects.create(name="Lights", slug="lights")
        lamps = Category.objects.create(name="Lamps", slug="lamps", parent=lights)
        desk_lamp, chair = product("Desk lamp"), product("Chair")
        desk_lamp.categories.add(lamps)

        assert list(manager.get(PAGE, {"topseller_category_filter": lights.id}).context["page"]) == [desk_lamp]
        assert list(manager.get(PAGE, {"topseller_category_filter": "None"}).context["page"]) == [chair]

    def test_shows_only_active_products_when_asked(self, manager):
        lamp, _ = product("Lamp", active=True), product("Chair", active=False)

        page = manager.get(PAGE, {"topseller_only_active": "1"}).context["page"]
        everything = manager.get(PAGE).context["page"]

        assert list(page) == [lamp]
        assert len(everything) == 2

    def test_only_active_products_stay_after_changes_and_paging(self, manager):
        for i in range(51):
            product(f"Lamp {i}", active=True)
        chair, _ = product("Chair", active=True), product("Sofa", active=False)
        manager.get(PAGE, {"topseller_only_active": "1"})

        response = manager.post(ADD, {f"product-{chair.id}": "on"}, follow=True)
        second_page = manager.get(PAGE, {"page": 2}).context["page"]

        assert response.context["only_active"] is True
        assert all(p.active for p in response.context["page"])
        assert [p.active for p in second_page] == [True]  # 51 active products left, without the inactive Sofa

    def test_paging_keeps_the_filters_in_the_session(self, manager):
        for i in range(51):
            product(f"Lamp {i}")
        product("Chair")
        manager.get(PAGE, {"filter": "lamp"})

        page = manager.get(PAGE, {"page": 2}).context["page"]

        assert len(page) == 1 and page[0].name.startswith("Lamp")

    def test_a_page_beyond_the_last_shows_no_products(self, manager):
        product("Lamp")

        assert manager.get(PAGE, {"page": 5}).context["page"] == 0


ADD = reverse("lfs_manage_add_topseller")
REMOVE = reverse("lfs_manage_delete_topseller")
SORT = reverse("lfs_manage_sort_topseller")


def topsellers(*names: str) -> list[Topseller]:
    """Create topsellers for new products with the given names, in this order."""
    return [Topseller.objects.create(product=product(n), position=(i + 1) * 10) for i, n in enumerate(names)]


def sort(client, ids: list) -> object:
    return client.post(SORT, json.dumps({"topseller_ids": ids}), content_type="application/json")


class TestChanges:
    def test_adds_the_checked_products_at_the_end_in_the_given_order(self, manager):
        topsellers("Lamp")
        chair, table = product("Chair"), product("Table")

        manager.post(ADD, {f"product-{chair.id}": "on", f"product-{table.id}": "on"})

        assert entries() == [("Lamp", 10), ("Chair", 20), ("Table", 30)]

    def test_adds_dropped_products_at_the_drop_position(self, manager):
        topsellers("Lamp", "Table")
        chair, sofa = product("Chair"), product("Sofa")

        manager.post(ADD, {f"product-{chair.id}": "on", f"product-{sofa.id}": "on", "position": "1"})

        assert entries() == [("Lamp", 10), ("Chair", 20), ("Sofa", 30), ("Table", 40)]

    def test_after_a_change_the_page_keeps_the_products_filter(self, manager):
        chair = product("Chair")
        product("Lamp")
        manager.get(PAGE, {"filter": "lamp"})

        response = manager.post(ADD, {f"product-{chair.id}": "on"}, follow=True)

        assert response.context["filter"] == "lamp"
        assert [p.name for p in response.context["page"]] == ["Lamp"]

    def test_removes_the_checked_topsellers_and_renumbers_the_rest(self, manager):
        lamp, chair, table, sofa = topsellers("Lamp", "Chair", "Table", "Sofa")

        manager.post(REMOVE, {"action": "remove", f"product-{chair.id}": "on", f"product-{sofa.id}": "on"})

        assert entries() == [("Lamp", 10), ("Table", 20)]
        assert Product.objects.count() == 4

    def test_removes_nothing_without_the_remove_action(self, manager):
        (lamp,) = topsellers("Lamp")

        manager.post(REMOVE, {f"product-{lamp.id}": "on"})

        assert Topseller.objects.count() == 1

    def test_other_fields_are_ignored(self, manager):
        (lamp,) = topsellers("Lamp")
        chair = product("Chair")

        manager.post(ADD, {"csrfmiddlewaretoken": "x", "keep-filters": "1", f"product-{chair.id}": "on"})
        manager.post(REMOVE, {"action": "remove", "keep-filters": "1", "filter": "x", f"product-{lamp.id}": "on"})

        assert entries() == [("Chair", 10)]

    def test_sorting_stores_the_new_order(self, manager):
        lamp, chair = topsellers("Lamp", "Chair")

        sort(manager, [chair.id, lamp.id])

        assert entries() == [("Chair", 10), ("Lamp", 20)]

    def test_sorting_several_moved_topsellers_stores_the_new_order(self, manager):
        lamp, chair, table, sofa = topsellers("Lamp", "Chair", "Table", "Sofa")

        sort(manager, [table.id, sofa.id, lamp.id, chair.id])

        assert entries() == [("Table", 10), ("Sofa", 20), ("Lamp", 30), ("Chair", 40)]


def _fill(key: str, ids: dict[str, str]) -> str:
    """Replace a placeholder product name in a form key by the product's id."""
    for name, id_ in ids.items():
        key = key.replace(name, id_)
    return key


class TestInvalidChanges:
    """Requests with ids that do not fit are refused as a whole: nothing is stored, so the list cannot end up in a
    state the manager did not see."""

    @pytest.mark.parametrize(
        "data",
        [
            {"product-CHAIR": "on", "product-999999": "on"},
            {"product-CHAIR": "on", "product-abc": "on"},
            {"product-CHAIR": "on", "product-LAMP": "on"},
            {"product-CHAIR": "on", "position": "x"},
            {"product-CHAIR": "on", "position": "-1"},
            {"position": "1"},
        ],
        ids=[
            "unknown product",
            "no number",
            "already a topseller",
            "position no number",
            "negative position",
            "no products",
        ],
    )
    def test_adding_unknown_or_listed_products_or_at_an_invalid_position_is_refused(self, manager, data):
        (lamp,) = topsellers("Lamp")
        chair = product("Chair")
        ids = {"LAMP": str(lamp.product_id), "CHAIR": str(chair.id)}
        data = {_fill(k, ids): v for k, v in data.items()}

        response = manager.post(ADD, data)

        assert response.status_code == 400
        assert entries() == [("Lamp", 10)]

    def test_removing_nothing_is_refused(self, manager):
        """A drop that lost its rows must not look like a saved change."""
        response = manager.post(REMOVE, {"action": "remove", "keep-filters": "1"})

        assert response.status_code == 400

    @pytest.mark.parametrize("bad_id", ["999999", "abc"])
    def test_removing_unknown_topsellers_is_refused(self, manager, bad_id):
        lamp, chair = topsellers("Lamp", "Chair")

        response = manager.post(REMOVE, {"action": "remove", f"product-{lamp.id}": "on", f"product-{bad_id}": "on"})

        assert response.status_code == 400
        assert entries() == [("Lamp", 10), ("Chair", 20)]

    @pytest.mark.parametrize("bad_id", [999999, "abc"])
    def test_sorting_with_unknown_topsellers_is_refused(self, manager, bad_id):
        lamp, chair = topsellers("Lamp", "Chair")

        response = sort(manager, [chair.id, bad_id, lamp.id])

        assert response.status_code == 400
        assert entries() == [("Lamp", 10), ("Chair", 20)]


def test_users_without_the_manage_permission_change_nothing(client, regular_user, shop):
    lamp, chair = topsellers("Lamp", "Chair")
    table = product("Table")
    client.force_login(regular_user)

    client.post(ADD, {f"product-{table.id}": "on", "position": "0"})
    client.post(REMOVE, {"action": "remove", f"product-{lamp.id}": "on"})
    sort(client, [chair.id, lamp.id])

    assert entries() == [("Lamp", 10), ("Chair", 20)]


def test_the_shop_shows_added_and_removed_topsellers_at_once(manager):
    """The shop caches its topsellers; changes in the management must reach it without waiting for the cache."""
    from lfs.marketing.utils import get_topseller

    lamp, chair = product("Lamp", active=True), product("Chair", active=True)
    Topseller.objects.create(product=lamp)
    assert get_topseller() == [lamp]

    manager.post(reverse("lfs_manage_add_topseller"), {f"product-{chair.id}": "on"})
    assert set(get_topseller()) == {lamp, chair}

    manager.post(
        reverse("lfs_manage_delete_topseller"),
        {"action": "remove", f"product-{Topseller.objects.get(product=lamp).id}": "on"},
    )
    assert get_topseller() == [chair]
