"""The accessories and related products tabs of a product, tested through real requests as a shop manager: the
products offered to pick (search, category, only active ones, scrolling), the picked products, and saving them as a
whole with the save pill. Accessories are ordered and have a quantity; related products are a set."""

import re

import pytest
from django.core.cache import cache
from django.test import Client
from django.urls import reverse

from lfs.catalog.models import Category, Product, ProductAccessories
from lfs.catalog.settings import PRODUCT_WITH_VARIANTS, VARIANT

pytestmark = pytest.mark.django_db

TABS = ["accessories", "related"]


@pytest.fixture
def host(shop) -> Product:
    """The product whose tabs are shown."""
    return Product.objects.create(name="Host", slug="host", active=True)


def page(tab: str, product: Product) -> str:
    return reverse(f"lfs_manage_product_{tab}", kwargs={"id": product.id})


def product(name: str, **kwargs: object) -> Product:
    """An active product, unless asked otherwise: the tabs offer only active products by default."""
    kwargs.setdefault("active", True)
    return Product.objects.create(name=name, slug=name.lower().replace(" ", "-"), **kwargs)


def pick(tab: str, host: Product, *products: Product) -> None:
    """Store the products as the host's accessories (in this order) or related products."""
    for index, picked in enumerate(products):
        if tab == "accessories":
            ProductAccessories.objects.create(product=host, accessory=picked, position=(index + 1) * 10)
        else:
            host.related_products.add(picked)


def picked(tab: str, host: Product) -> list[str]:
    """The names of the host's accessories in their order, or of its related products by name."""
    if tab == "accessories":
        return list(host.productaccessories_product.order_by("position").values_list("accessory__name", flat=True))
    return list(host.related_products.order_by("name").values_list("name", flat=True))


def accessories(host: Product) -> list[tuple[str, int, float]]:
    """The host's accessories as (name, position, quantity)."""
    return list(
        host.productaccessories_product.order_by("position").values_list("accessory__name", "position", "quantity")
    )


def save(client: Client, tab: str, host: Product, *products: Product, follow: bool = False, **data: object) -> object:
    """Save the tab's list as the products in the given order, as the save pill does; accessories get quantity 1.
    ``data`` adds further form fields."""
    form: dict[str, object] = {"products": [p.id for p in products]}
    if tab == "accessories":
        form.update({f"quantity-{p.id}": "1" for p in products})
    form.update(data)
    return client.post(page(tab, host), form, follow=follow)


@pytest.mark.parametrize("tab", TABS)
class TestOffered:
    def test_offers_neither_the_product_itself_nor_the_picked_ones(self, manager, host, tab):
        lamp, chair = product("Lamp"), product("Chair")
        pick(tab, host, lamp)

        context = manager.get(page(tab, host)).context

        assert list(context["page"]) == [chair]
        assert context["listed"] == [lamp]

    def test_products_are_sorted_by_the_name_shown_with_the_variants_after_their_parent(self, manager, host, tab):
        lamp = product("Lamp", sub_type=PRODUCT_WITH_VARIANTS)
        product("zz-blue", parent=lamp, sub_type=VARIANT, active_name=False, variant_position=1)
        product("aa-red", parent=lamp, sub_type=VARIANT, active_name=False, variant_position=2)
        product("Chair")

        offered = manager.get(page(tab, host)).context["page"]

        assert [p.slug for p in offered] == ["chair", "lamp", "zz-blue", "aa-red"]

    def test_search_finds_by_name_sku_and_a_variants_inherited_sku(self, manager, host, tab):
        lamp = product("Lamp", sku="L-1", sub_type=PRODUCT_WITH_VARIANTS)
        red = product("Red", parent=lamp, sub_type=VARIANT, active_name=False, active_sku=False)
        product("Chair")

        offered = manager.get(page(tab, host), {"filter": "L-1"}).context["page"]

        assert set(offered) == {lamp, red}

    def test_filters_by_a_category_with_its_subcategories_or_by_no_category(self, manager, host, tab):
        lights = Category.objects.create(name="Lights", slug="lights")
        lamps = Category.objects.create(name="Lamps", slug="lamps", parent=lights)
        desk_lamp, chair = product("Desk lamp"), product("Chair")
        desk_lamp.categories.add(lamps)

        by_category = manager.get(page(tab, host), {f"{tab}_category_filter": lights.id}).context["page"]
        without = manager.get(page(tab, host), {f"{tab}_category_filter": "None"}).context["page"]

        assert list(by_category) == [desk_lamp]
        assert list(without) == [chair]

    def test_offers_the_categories_with_their_path(self, manager, host, tab):
        lights = Category.objects.create(name="Lights", slug="lights")
        lamps = Category.objects.create(name="Lamps", slug="lamps", parent=lights)

        html = manager.get(page(tab, host)).content.decode()

        options = re.findall(r'<option value="(\d+)" data-path="([^"]*)"[^>]*>([^<]*)</option>', html)
        assert options == [(str(lights.id), "", "Lights"), (str(lamps.id), "Lights", "Lamps")]

    def test_offers_only_active_products_until_switched_off(self, manager, host, tab):
        lamp, chair = product("Lamp"), product("Chair", active=False)

        response = manager.get(page(tab, host))
        everything = manager.get(page(tab, host), {f"{tab}_only_active": "0"}).context["page"]

        assert list(response.context["page"]) == [lamp]
        assert re.search(rf'name="{tab}_only_active"[^>]*value="1"[^>]*checked', response.content.decode())
        assert set(everything) == {lamp, chair}

    def test_switching_back_on_offers_only_active_products_again(self, manager, host, tab):
        """htmx sends the switch's own "1" first and the hidden "0" it includes after it."""
        lamp, _ = product("Lamp"), product("Chair", active=False)
        manager.get(page(tab, host), {f"{tab}_only_active": "0"})

        response = manager.get(page(tab, host), {f"{tab}_only_active": ["1", "0"]})
        reloaded = manager.get(page(tab, host), {"keep-filters": "1"})

        assert list(response.context["page"]) == [lamp]
        assert list(reloaded.context["page"]) == [lamp]

    def test_only_active_leaves_out_what_the_list_marks_inactive(self, manager, host, tab):
        """A variant of an inactive product and a product with variants without an active variant are marked
        inactive, so the filter leaves them out too."""
        lamp = product("Lamp")
        sofa = product("Sofa", active=False, sub_type=PRODUCT_WITH_VARIANTS)
        product("Sofa Red", parent=sofa, sub_type=VARIANT)
        shirt = product("Shirt", sub_type=PRODUCT_WITH_VARIANTS)
        product("Shirt S", active=False, parent=shirt, sub_type=VARIANT)
        table = product("Table", sub_type=PRODUCT_WITH_VARIANTS)
        oak = product("Table Oak", parent=table, sub_type=VARIANT)

        offered = list(manager.get(page(tab, host)).context["page"])

        assert offered == [lamp, table, oak]
        assert all(p.is_active() for p in offered)

    def test_the_products_end_with_a_row_that_loads_the_next_ones_with_the_same_filters(self, manager, host, tab):
        for i in range(51):
            product(f"Lamp {i:02}")
        product("Chair")

        first = manager.get(page(tab, host), {"filter": "lamp"}).content.decode()
        second = manager.get(page(tab, host), {"page": 2, "keep-filters": "1"})

        assert re.search(r'<tr[^>]*hx-get="[^"]*\?page=2&amp;keep-filters=1"[^>]*hx-trigger="intersect once"', first)
        assert [p.name for p in second.context["page"]] == ["Lamp 50"]
        offered = re.search(r'<tbody id="products-table".*?</tbody>', second.content.decode(), re.S).group(0)
        assert 'hx-trigger="intersect once"' not in offered  # the sidebar loads the same way

    def test_the_filters_of_one_tab_do_not_filter_the_other(self, manager, host, tab):
        """Both tabs keep their filters for scrolling, each its own."""
        product("Lamp"), product("Chair")
        other = "related" if tab == "accessories" else "accessories"
        manager.get(page(other, host), {"filter": "lamp"})

        offered = manager.get(page(tab, host), {"keep-filters": "1"}).context["page"]

        assert len(offered) == 2

    def test_variants_show_their_options_and_the_kind_of_product(self, manager, host, tab):
        from lfs.manage.tests.topsellers.test_topseller_views import lamp_with_variants

        red, blue = lamp_with_variants("Red", "Blue")
        pick(tab, host, blue)

        html = manager.get(page(tab, host)).content.decode()

        assert "Colour: Red" in html and "Colour: Blue" in html
        assert re.search(r'<i class="bi bi-box-seam[^"]*"[^>]*title="Variant"', html)

    def test_the_form_sends_the_picked_products(self, manager, host, tab):
        lamp, chair, sofa = product("Lamp"), product("Chair"), product("Sofa")
        pick(tab, host, lamp, chair)

        html = manager.get(page(tab, host)).content.decode()

        sent = re.findall(r'name="products" value="(\d+)"[^>]*checked', html)
        expected = [lamp, chair] if tab == "accessories" else [chair, lamp]  # accessories in order, related by name
        assert sent == [str(p.id) for p in expected]
        assert re.search(rf'name="products" value="{sofa.id}"', html)

    def test_the_picked_products_of_an_unordered_list_cannot_be_sorted(self, manager, host, tab):
        html = manager.get(page(tab, host)).content.decode()

        attrs = re.search(r'<tbody id="sortable-table"[^>]*>', html).group(0)
        assert ("data-unordered" in attrs) == (tab == "related")

    def test_the_variant_switch_is_part_of_the_form_for_variants_only(self, manager, host, tab):
        field = "active_accessories" if tab == "accessories" else "active_related_products"
        variant = product("Red", parent=host, sub_type=VARIANT)

        for_variant = manager.get(page(tab, variant)).content.decode()
        for_product = manager.get(page(tab, host)).content.decode()

        assert re.search(rf'<input[^>]*name="{field}"[^>]*form="product-list-form"', for_variant)
        assert f'name="{field}"' not in for_product


def test_accessories_show_their_quantity_and_new_ones_start_with_one(manager, host):
    lamp, chair = product("Lamp"), product("Chair")
    ProductAccessories.objects.create(product=host, accessory=lamp, quantity=2.5)

    html = manager.get(page("accessories", host)).content.decode()

    assert re.search(rf'name="quantity-{lamp.id}"[^>]*value="2.5"', html)
    assert re.search(rf'name="quantity-{chair.id}"[^>]*value="1"', html)


def test_related_products_have_no_quantity(manager, host):
    product("Lamp")

    html = manager.get(page("related", host)).content.decode()

    assert 'name="quantity-' not in html


class TestSave:
    def test_accessories_are_stored_in_the_given_order_with_their_quantities(self, manager, host):
        lamp, chair, table = product("Lamp"), product("Chair"), product("Table")
        pick("accessories", host, lamp, chair, table)
        kept = ProductAccessories.objects.get(accessory=lamp).pk
        sofa = product("Sofa")

        response = manager.post(
            page("accessories", host),
            {"products": [sofa.id, table.id, lamp.id], f"quantity-{sofa.id}": "2", f"quantity-{table.id}": "1.5"}
            | {f"quantity-{lamp.id}": "1", f"quantity-{chair.id}": "9"},
        )

        assert accessories(host) == [("Sofa", 10, 2.0), ("Table", 20, 1.5), ("Lamp", 30, 1.0)]
        assert ProductAccessories.objects.get(accessory=lamp).pk == kept
        assert response["Location"] == page("accessories", host) + "?keep-filters=1"

    def test_related_products_are_stored_as_given(self, manager, host):
        lamp, chair = product("Lamp"), product("Chair")
        pick("related", host, lamp, chair)
        sofa = product("Sofa")

        response = save(manager, "related", host, sofa, lamp)

        assert picked("related", host) == ["Lamp", "Sofa"]
        assert response["Location"] == page("related", host) + "?keep-filters=1"

    @pytest.mark.parametrize("tab", TABS)
    def test_saving_an_empty_list_removes_all(self, manager, host, tab):
        pick(tab, host, product("Lamp"), product("Chair"))

        save(manager, tab, host)

        assert picked(tab, host) == []

    @pytest.mark.parametrize("tab", TABS)
    def test_after_saving_the_tab_keeps_the_products_filter_and_tells_so(self, manager, host, tab):
        chair = product("Chair")
        product("Lamp")
        manager.get(page(tab, host), {"filter": "lamp"})

        response = save(manager, tab, host, chair, follow=True)

        assert [p.name for p in response.context["page"]] == ["Lamp"]
        updated = "Accessories have been saved." if tab == "accessories" else "Related products have been saved."
        assert updated in response.content.decode()

    @pytest.mark.parametrize("tab", TABS)
    @pytest.mark.parametrize("bad", ["999999", "abc", "-1", "LAMP", "HOST"])
    def test_unknown_or_repeated_products_or_the_product_itself_are_refused(self, manager, host, tab, bad):
        lamp, chair = product("Lamp"), product("Chair")
        pick(tab, host, lamp, chair)
        bad = {"LAMP": str(lamp.id), "HOST": str(host.id)}.get(bad, bad)

        response = manager.post(
            page(tab, host),
            {"products": [lamp.id, bad, chair.id]} | {f"quantity-{i}": "1" for i in (lamp.id, bad, chair.id)},
        )

        assert response.status_code == 400
        assert picked(tab, host) == (["Lamp", "Chair"] if tab == "accessories" else ["Chair", "Lamp"])

    @pytest.mark.parametrize("quantity", ["0", "-1", "abc", "", "nan", "inf", "1e30", "0.0000001", None])
    def test_invalid_quantities_are_refused(self, manager, host, quantity):
        lamp, chair = product("Lamp"), product("Chair")
        pick("accessories", host, lamp)
        data = {"products": [chair.id, lamp.id], f"quantity-{lamp.id}": "3"}
        if quantity is not None:
            data[f"quantity-{chair.id}"] = quantity

        response = manager.post(page("accessories", host), data)

        assert response.status_code == 400
        assert accessories(host) == [("Lamp", 10, 1.0)]

    @pytest.mark.parametrize(
        "tab, field", [("accessories", "active_accessories"), ("related", "active_related_products")]
    )
    def test_the_variant_switch_is_saved_with_the_list(self, manager, host, tab, field):
        variant = product("Red", parent=host, sub_type=VARIANT)
        lamp = product("Lamp")

        save(manager, tab, variant, lamp, **{field: "on"})
        variant.refresh_from_db()
        assert getattr(variant, field) is True
        assert picked(tab, variant) == ["Lamp"]

        save(manager, tab, variant, lamp)
        variant.refresh_from_db()
        assert getattr(variant, field) is False

    @pytest.mark.parametrize("tab", TABS)
    def test_users_without_the_manage_permission_change_nothing(self, client, regular_user, host, tab):
        pick(tab, host, product("Lamp"))
        client.force_login(regular_user)

        save(client, tab, host, product("Table"))

        assert picked(tab, host) == ["Lamp"]


def test_the_shop_shows_changed_related_products_at_once(manager, host):
    """The shop caches the related products; changes in the management must reach it without waiting."""
    lamp, chair = product("Lamp"), product("Chair")
    host.related_products.add(lamp)
    cache.clear()
    assert list(Product.objects.get(pk=host.pk).get_related_products()) == [lamp]

    save(manager, "related", host, chair)

    assert list(Product.objects.get(pk=host.pk).get_related_products()) == [chair]
