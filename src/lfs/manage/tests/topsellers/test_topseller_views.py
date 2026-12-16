"""The topseller management, tested through real requests as a shop manager: the list of topsellers and of the
products that can be added (search, category, paging), and saving the list as a whole."""

import re

import pytest
from django.core.cache import cache
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from lfs.catalog.models import Category, Product, ProductPropertyValue, Property, PropertyGroup, PropertyOption
from lfs.catalog.settings import PRODUCT_WITH_VARIANTS, PROPERTY_SELECT_FIELD, PROPERTY_VALUE_TYPE_VARIANT, VARIANT
from lfs.marketing.models import Topseller

pytestmark = pytest.mark.django_db

PAGE = reverse("lfs_manage_topseller")


def product(name: str, **kwargs) -> Product:
    """An active product, unless asked otherwise: the page offers only active products by default."""
    kwargs.setdefault("active", True)
    return Product.objects.create(name=name, slug=name.lower().replace(" ", "-"), **kwargs)


def lamp_with_variants(*colours: str) -> list[Product]:
    """A lamp with a variant of each colour (a select field property), each taking the lamp's name."""
    lamp = Product.objects.create(
        name="Lamp", slug=f"lamp-{Product.objects.count()}", active=True, sub_type=PRODUCT_WITH_VARIANTS
    )
    color, _ = Property.objects.get_or_create(
        name="color", defaults={"title": "Colour", "type": PROPERTY_SELECT_FIELD, "variants": True}
    )
    group, _ = PropertyGroup.objects.get_or_create(name="Lamps")
    group.products.add(lamp)
    variants = []
    for position, colour in enumerate(colours):
        option = PropertyOption.objects.create(property=color, name=colour)
        variant = Product.objects.create(
            slug=f"{lamp.slug}-{position}", active=True, parent=lamp, sub_type=VARIANT, variant_position=position
        )
        ProductPropertyValue.objects.create(
            product=variant,
            property=color,
            property_group=group,
            value=str(option.id),
            type=PROPERTY_VALUE_TYPE_VARIANT,
        )
        variants.append(variant)
    return variants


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

    def test_the_form_sends_the_topsellers_in_their_order(self, manager):
        lamp, chair, sofa = product("Lamp"), product("Chair"), product("Sofa")
        Topseller.objects.create(product=lamp, position=20)
        Topseller.objects.create(product=chair, position=10)

        html = manager.get(PAGE).content.decode()

        sent = re.findall(r'name="products" value="(\d+)"[^>]*checked', html)
        offered = re.findall(r'name="products" value="(\d+)"', html)
        assert sent == [str(chair.id), str(lamp.id)]
        assert str(sofa.id) in offered  # can be moved into the list, but is not sent while it is not there

    def test_products_are_sorted_by_the_name_shown_with_the_variants_after_their_parent(self, manager):
        """A variant that takes its parent's name is sorted by it, not by its own unused name."""
        lamp = product("Lamp", sub_type=PRODUCT_WITH_VARIANTS)
        product("aa-red", parent=lamp, sub_type=VARIANT, active_name=False, variant_position=2)
        product("zz-blue", parent=lamp, sub_type=VARIANT, active_name=False, variant_position=1)
        product("%P XL", parent=lamp, sub_type=VARIANT, active_name=True, variant_position=3)
        for name in ("Mirror", "Chair"):
            product(name)

        page = manager.get(PAGE).context["page"]

        assert [(p.get_name(), p.slug) for p in page] == [
            ("Chair", "chair"),
            ("Lamp", "lamp"),
            ("Lamp", "zz-blue"),
            ("Lamp", "aa-red"),
            ("Lamp XL", "%p-xl"),
            ("Mirror", "mirror"),
        ]

    def test_the_icon_of_a_product_names_its_kind(self, manager):
        lamp = product("Lamp", sub_type=PRODUCT_WITH_VARIANTS)
        product("Red", parent=lamp, sub_type=VARIANT)

        html = manager.get(PAGE).content.decode()

        assert re.search(r'<i class="bi bi-collection[^"]*"[^>]*title="Product with variants"', html)
        assert re.search(r'<i class="bi bi-box-seam[^"]*"[^>]*title="Variant"', html)

    def test_variants_show_their_options(self, manager):
        """Variants that take their parent's name are told apart by their options, in both lists."""
        variant = lamp_with_variants("Red", "Blue")[-1]
        Topseller.objects.create(product=variant)

        html = manager.get(PAGE).content.decode()

        assert re.search(r"Colour: Red", html)
        assert re.search(r"Colour: Blue", html)  # in the list on the right

    def test_the_options_of_more_variants_need_no_more_queries(self, manager):
        lamp_with_variants("Red", "Blue")
        with CaptureQueriesContext(connection) as two:
            manager.get(PAGE)
        lamp_with_variants(*(f"Colour {i}" for i in range(10)))
        with CaptureQueriesContext(connection) as twelve:
            html = manager.get(PAGE).content.decode()

        assert "Colour: Colour 9" in html
        assert len(twelve) == len(two)

    def test_search_finds_by_name_sku_and_a_variants_inherited_name_or_sku(self, manager):
        lamp = product("Lamp", sku="L-1", sub_type=PRODUCT_WITH_VARIANTS)
        red = product("Red", parent=lamp, sub_type=VARIANT, active_name=False, active_sku=False)
        by_sku = product("Something", sku="lamp-2")
        product("Chair")

        page = manager.get(PAGE, {"filter": "lamp"}).context["page"]
        by_parent_sku = manager.get(PAGE, {"filter": "L-1"}).context["page"]

        assert set(page) == {lamp, red, by_sku}
        assert set(by_parent_sku) == {lamp, red}

    def test_offers_the_categories_as_a_tree_sorted_by_name(self, manager):
        lights = Category.objects.create(name="Lights", slug="lights")
        lamps = Category.objects.create(name="Lamps", slug="lamps", parent=lights)
        desk = Category.objects.create(name="Desk & table", slug="desk", parent=lamps)
        chairs = Category.objects.create(name="Chairs", slug="chairs", position=99)

        html = manager.get(PAGE).content.decode()

        options = re.findall(r'<option value="(\d+)" data-path="([^"]*)"[^>]*>([^<]*)</option>', html)
        assert options == [
            (str(chairs.id), "", "Chairs"),
            (str(lights.id), "", "Lights"),
            (str(lamps.id), "Lights", "Lamps"),
            (str(desk.id), "Lights › Lamps", "Desk &amp; table"),
        ]

    def test_more_categories_need_no_more_queries(self, manager):
        parent = Category.objects.create(name="Lights", slug="lights")
        with CaptureQueriesContext(connection) as one:
            manager.get(PAGE)
        for i in range(10):
            parent = Category.objects.create(name=f"Sub {i}", slug=f"sub-{i}", parent=parent)
        with CaptureQueriesContext(connection) as eleven:
            manager.get(PAGE)

        assert len(eleven) == len(one)

    def test_filters_by_a_category_with_its_subcategories_or_by_no_category(self, manager):
        lights = Category.objects.create(name="Lights", slug="lights")
        lamps = Category.objects.create(name="Lamps", slug="lamps", parent=lights)
        desk_lamp, chair = product("Desk lamp"), product("Chair")
        desk_lamp.categories.add(lamps)

        assert list(manager.get(PAGE, {"topseller_category_filter": lights.id}).context["page"]) == [desk_lamp]
        assert list(manager.get(PAGE, {"topseller_category_filter": "None"}).context["page"]) == [chair]

    def test_shows_only_active_products_by_default(self, manager):
        lamp, _ = product("Lamp"), product("Chair", active=False)

        response = manager.get(PAGE)

        assert list(response.context["page"]) == [lamp]
        assert re.search(r'name="topseller_only_active"[^>]*value="1"[^>]*checked', response.content.decode())

    def test_shows_inactive_products_too_when_switched_off(self, manager):
        """Switched off, the form sends only the hidden "0"; switched on, htmx sends the switch's "1" before it."""
        lamp, chair = product("Lamp"), product("Chair", active=False)

        everything = manager.get(PAGE, {"topseller_only_active": "0"}).context["page"]
        kept = manager.get(PAGE, {"keep-filters": "1"}).context["page"]
        active = manager.get(PAGE, {"topseller_only_active": ["1", "0"]}).context["page"]

        assert set(everything) == {lamp, chair}
        assert set(kept) == {lamp, chair}
        assert list(active) == [lamp]

    def test_only_active_products_stay_after_changes_and_paging(self, manager):
        for i in range(51):
            product(f"Lamp {i}", active=True)
        chair, _ = product("Chair", active=True), product("Sofa", active=False)
        manager.get(PAGE, {"topseller_only_active": "1"})

        response = save(manager, chair, follow=True)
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

    def test_the_products_end_with_a_row_that_loads_the_next_ones(self, manager):
        """The products scroll on without end: the last row loads the next page when it is scrolled into view."""
        for i in range(51):
            product(f"Lamp {i}")

        first = manager.get(PAGE).content.decode()
        last = manager.get(PAGE, {"page": 2}).content.decode()

        assert re.search(r'<tr[^>]*hx-get="[^"]*\?page=2&amp;keep-filters=1"[^>]*hx-trigger="intersect once"', first)
        assert 'hx-trigger="intersect once"' not in last

    def test_after_saving_the_products_start_from_the_top(self, manager):
        """The products loaded by scrolling are not one page of their own, so a reload starts at the first."""
        for i in range(60):
            product(f"Lamp {i:02}")
        manager.get(PAGE, {"page": 2})

        response = save(manager, Product.objects.get(name="Lamp 00"), follow=True)

        assert response.context["page"].number == 1

    def test_a_page_beyond_the_last_shows_no_products(self, manager):
        product("Lamp")

        assert manager.get(PAGE, {"page": 5}).context["page"] == 0


SAVE = reverse("lfs_manage_save_topseller")


def topsellers(*names: str) -> list[Topseller]:
    """Create topsellers for new products with the given names, in this order."""
    return [Topseller.objects.create(product=product(n), position=(i + 1) * 10) for i, n in enumerate(names)]


def save(client, *products: Product, **kwargs) -> object:
    """Save the list of topsellers as the products in the given order, as the save pill does."""
    return client.post(SAVE, {"products": [p.id for p in products]}, **kwargs)


class TestSave:
    def test_removes_a_variant_without_a_parent(self, manager):
        # Shops have such variants in their data (Product.parent is SET_NULL); showing and removing one must not fail.
        lamp = product("Lamp", sub_type=PRODUCT_WITH_VARIANTS)
        red = product("Red", parent=lamp, sub_type=VARIANT)
        Topseller.objects.create(product=red)
        Product.objects.filter(pk=red.pk).update(parent=None)
        cache.clear()  # nothing remembers the parent's categories, as in a running shop later on

        page = manager.get(PAGE)
        response = save(manager)

        assert page.status_code == 200
        assert response.status_code == 302
        assert entries() == []

    def test_stores_the_list_as_given_adding_removing_and_sorting_at_once(self, manager):
        lamp, chair, table = topsellers("Lamp", "Chair", "Table")
        sofa = product("Sofa")

        response = save(manager, sofa, table.product, lamp.product)

        assert entries() == [("Sofa", 10), ("Table", 20), ("Lamp", 30)]
        assert Product.objects.count() == 4
        assert response["Location"] == PAGE + "?keep-filters=1"

    def test_keeps_the_entries_that_stay(self, manager):
        lamp, chair = topsellers("Lamp", "Chair")

        save(manager, chair.product, lamp.product)

        assert set(Topseller.objects.values_list("pk", flat=True)) == {lamp.pk, chair.pk}

    def test_saving_an_empty_list_removes_all_topsellers(self, manager):
        topsellers("Lamp", "Chair")

        save(manager)

        assert entries() == []

    def test_after_saving_the_page_keeps_the_products_filter(self, manager):
        chair = product("Chair")
        product("Lamp")
        manager.get(PAGE, {"filter": "lamp"})

        response = save(manager, chair, follow=True)

        assert response.context["filter"] == "lamp"
        assert [p.name for p in response.context["page"]] == ["Lamp"]

    def test_other_fields_are_ignored(self, manager):
        chair = product("Chair")

        manager.post(SAVE, {"csrfmiddlewaretoken": "x", "keep-filters": "1", "products": [chair.id]})

        assert entries() == [("Chair", 10)]


class TestInvalidSave:
    """A list with products that do not fit is refused as a whole: nothing is stored, so the list cannot end up in a
    state the manager did not see."""

    @pytest.mark.parametrize("bad", ["999999", "abc", "-1", "LAMP"], ids=["unknown", "no number", "negative", "twice"])
    def test_unknown_or_repeated_products_are_refused(self, manager, bad):
        lamp, chair = topsellers("Lamp", "Chair")
        bad = str(lamp.product_id) if bad == "LAMP" else bad

        response = manager.post(SAVE, {"products": [lamp.product_id, bad, chair.product_id]})

        assert response.status_code == 400
        assert entries() == [("Lamp", 10), ("Chair", 20)]


def test_users_without_the_manage_permission_change_nothing(client, regular_user, shop):
    lamp, chair = topsellers("Lamp", "Chair")
    client.force_login(regular_user)

    save(client, chair.product, product("Table"))

    assert entries() == [("Lamp", 10), ("Chair", 20)]


def test_the_shop_shows_added_and_removed_topsellers_at_once(manager):
    """The shop caches its topsellers; changes in the management must reach it without waiting for the cache."""
    from lfs.marketing.utils import get_topseller

    lamp, chair = product("Lamp", active=True), product("Chair", active=True)
    Topseller.objects.create(product=lamp)
    assert get_topseller() == [lamp]

    save(manager, lamp, chair)
    assert set(get_topseller()) == {lamp, chair}

    save(manager, chair)
    assert get_topseller() == [chair]
