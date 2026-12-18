"""The product views of the shop through real requests: the product page, switching variants (by the product form
and by ajax), the packing calculation, and file downloads."""

import json
from types import SimpleNamespace

import pytest
from django.contrib.auth.models import User
from django.core.files.base import ContentFile
from django.contrib.messages import get_messages
from django.urls import reverse
from django.utils import translation

from lfs.cart.models import CartItem
from lfs.catalog.models import (
    File,
    Product,
    ProductPropertyValue,
    Property,
    PropertyGroup,
    PropertyOption,
)
from lfs.catalog.settings import (
    CHOICES_YES,
    PRODUCT_WITH_VARIANTS,
    PROPERTY_SELECT_FIELD,
    PROPERTY_TEXT_FIELD,
    PROPERTY_VALUE_TYPE_DISPLAY,
    PROPERTY_VALUE_TYPE_VARIANT,
    VARIANT,
)

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("shop", "media_root")]


@pytest.fixture
def shirt():
    """A shirt with variants by colour: only a red variant exists, green does not."""
    shirt = Product.objects.create(name="Shirt", slug="shirt", price=10, sub_type=PRODUCT_WITH_VARIANTS, active=True)
    group = PropertyGroup.objects.create(name="T-Shirts")
    group.products.set([shirt])
    colour = Property.objects.create(name="Colour")
    red = PropertyOption.objects.create(name="Red", property=colour)
    green = PropertyOption.objects.create(name="Green", property=colour)
    red_shirt = Product.objects.create(name="Red shirt", slug="red-shirt", sub_type=VARIANT, parent=shirt, active=True)
    ProductPropertyValue.objects.create(
        product=red_shirt, property=colour, property_group=group, value=str(red.pk), type=PROPERTY_VALUE_TYPE_VARIANT
    )
    return SimpleNamespace(
        product=shirt,
        red_shirt=red_shirt,
        field=f"property_{group.pk}|{colour.pk}",  # the form field of the colour on the product page
        red=red,
        green=green,
    )


class TestProductPage:
    def test_shows_an_active_product(self, client):
        spade = Product.objects.create(name="Spade", slug="spade", price=10, active=True)

        response = client.get(reverse("lfs_product", args=["spade"]))

        assert response.context["product"] == spade
        assert response.context["canonical_url"] == "http://testserver/product/spade/"

    def test_an_inactive_product_is_only_shown_to_a_superuser(self, client, shirt):
        Product.objects.filter(pk=shirt.product.pk).update(active=False)

        assert client.get(reverse("lfs_product", args=["shirt"])).status_code == 404

        client.force_login(User.objects.create_superuser("admin", "admin@example.com", "secret"))
        assert client.get(reverse("lfs_product", args=["shirt"])).status_code == 200

    def test_a_variant_points_search_engines_to_its_parent(self, client, shirt):
        response = client.get(reverse("lfs_product", args=["red-shirt"]))

        assert response.context["canonical_url"] == "http://testserver/product/shirt/"

    def test_a_product_with_variants_shows_the_price_of_its_first_variant_by_position(self, client):
        """Without a chosen default variant the database decided which unnamed variant the page showed, so the
        price changed between runs (hig, 30.11.2026: 174,33 / 157,95 / 126,36)."""
        fence = Product.objects.create(name="Fence", slug="fence", sub_type=PRODUCT_WITH_VARIANTS, active=True)
        for slug, position, price in (
            ("fence-30", 30, "174.33"),
            ("fence-10", 10, "126.36"),
            ("fence-20", 20, "157.95"),
        ):
            Product.objects.create(
                slug=slug,
                sub_type=VARIANT,
                parent=fence,
                variant_position=position,
                active=True,
                active_price=True,
                price=price,
            )

        response = client.get(reverse("lfs_product", args=["fence"]))

        # the variants list shows every price; the price of the shown product is the standard price
        assert '<span class="standard-price-value">126.36 EUR*</span>' in response.content.decode()

    def test_remembers_the_recently_viewed_products_newest_first(self, client, shirt, settings):
        settings.LFS_RECENT_PRODUCTS_LIMIT = 2
        for n in range(4):
            Product.objects.create(name=f"P{n}", slug=f"p{n}", active=True)

        def visit(*slugs):
            for slug in slugs:
                client.get(reverse("lfs_product", args=[slug]))
            return client.session["RECENT_PRODUCTS"]

        assert visit("p0", "p1", "p0") == ["p0", "p1"]  # each product once
        # one more than the limit, as the portlet leaves out the product that is being viewed
        assert visit("p2", "p3") == ["p3", "p2", "p0"]

    def test_shows_several_displayed_values_of_a_property_in_one_line(self, client):
        door = Product.objects.create(name="Door", slug="door", price=10, active=True)
        hand = Property.objects.create(
            name="hand", title="DIN Richtung", type=PROPERTY_SELECT_FIELD, display_on_product=True, position=1
        )
        material = Property.objects.create(
            name="material", title="Material", type=PROPERTY_TEXT_FIELD, display_on_product=True, position=2
        )
        right = PropertyOption.objects.create(name="rechts", property=hand, position=2)
        left = PropertyOption.objects.create(name="links", property=hand, position=1)
        for prop, value in ((hand, right.pk), (hand, left.pk), (material, "Holz")):
            ProductPropertyValue.objects.create(
                product=door, property=prop, value=str(value), type=PROPERTY_VALUE_TYPE_DISPLAY
            )

        text = " ".join(client.get(reverse("lfs_product", args=["door"])).content.decode().split())

        assert text.count("DIN Richtung:") == 1
        assert "DIN Richtung: links, rechts" in text
        assert "Material: Holz" in text


class TestSwitchingVariants:
    def test_the_product_form_goes_to_the_chosen_variant(self, client, shirt):
        response = client.post(
            reverse("lfs_product_dispatcher"), {"product_id": shirt.product.pk, shirt.field: shirt.red.pk}
        )

        assert response["Location"] == shirt.red_shirt.get_absolute_url()

    def test_a_combination_without_variant_falls_back_to_the_default_variant(self, client, shirt):
        response = client.post(
            reverse("lfs_product_dispatcher"), {"product_id": shirt.product.pk, shirt.field: shirt.green.pk}
        )

        assert response["Location"] == shirt.red_shirt.get_absolute_url()
        assert [str(m) for m in get_messages(response.wsgi_request)] == [
            "The chosen combination of properties is not deliverable."
        ]

    def test_the_message_about_an_undeliverable_combination_is_translated(self, client, shirt):
        with translation.override("de"):
            response = client.post(
                reverse("lfs_product_dispatcher"), {"product_id": shirt.product.pk, shirt.field: shirt.green.pk}
            )

        assert [str(m) for m in get_messages(response.wsgi_request)] == [
            "Die gewählte Kombination von Eigenschaften ist nicht lieferbar"
        ]

    def test_a_product_without_variants_stays_where_it_is(self, client):
        product = Product.objects.create(name="Plain", slug="plain", active=True)

        response = client.post(reverse("lfs_product_dispatcher"), {"product_id": product.pk})

        assert response["Location"] == product.get_absolute_url()

    def test_the_add_to_cart_button_adds_to_the_cart(self, client, shirt):
        client.post(reverse("lfs_product_dispatcher"), {"action": "add-to-cart", "product_id": shirt.red_shirt.pk})

        assert [item.product for item in CartItem.objects.all()] == [shirt.red_shirt]

    def test_by_ajax_the_chosen_variant_is_shown(self, client, shirt):
        response = client.post(
            reverse("lfs_select_variant_from_properties"), {"product_id": shirt.red_shirt.pk, shirt.field: shirt.red.pk}
        )

        assert json.loads(response.content)["message"] == "The product has been changed according to your selection."
        assert response.context["product"] == shirt.red_shirt

    def test_by_ajax_a_combination_without_variant_shows_the_default_variant(self, client, shirt):
        response = client.post(
            reverse("lfs_select_variant_from_properties"),
            {"product_id": shirt.red_shirt.pk, shirt.field: shirt.green.pk},
        )

        assert json.loads(response.content)["message"] == "The chosen combination of properties is not deliverable."
        assert response.context["product"] == shirt.red_shirt

    def test_by_ajax_an_unknown_product_shows_nothing(self, client, shirt):
        response = client.post(reverse("lfs_select_variant_from_properties"), {"product_id": 999})

        assert response.content == b""

    def test_selecting_a_variant_from_the_list_shows_it(self, client, shirt):
        response = client.post(reverse("lfs_select_variant"), {"variant_id": shirt.red_shirt.pk})

        assert json.loads(response.content)["message"] == "The product has been changed according to your selection."
        assert response.context["product"] == shirt.red_shirt


class TestPacking:
    @pytest.fixture
    def tiles(self):
        """Tiles that cost 10 each and are sold in packs of 2."""
        return Product.objects.create(
            name="Tiles", slug="tiles", price=10, active=True, active_packing_unit=CHOICES_YES, packing_unit=2
        )

    def test_rounds_up_to_whole_packs(self, client, tiles):
        response = client.post(reverse("lfs_calculate_packing", args=[tiles.pk]), {"quantity": "3"})

        assert (response.context["packs"], response.context["real_quantity"], response.context["price"]) == (2, 4, 40)

    def test_an_unreadable_quantity_counts_as_one(self, client, tiles):
        response = client.post(reverse("lfs_calculate_packing", args=[tiles.pk]), {"quantity": "abc"})

        assert (response.context["packs"], response.context["real_quantity"]) == (1, 2)

    @pytest.mark.parametrize("quantity", ["nan", "inf", "1e300"])
    def test_a_quantity_that_is_no_finite_number_counts_as_one(self, client, tiles, quantity):
        response = client.post(reverse("lfs_calculate_packing", args=[tiles.pk]), {"quantity": quantity})

        assert (response.context["packs"], response.context["real_quantity"]) == (1, 2)


class TestFileDownload:
    def test_delivers_the_stored_file_as_attachment_named_after_its_title(self, client):
        file = File.objects.create(title="Datasheet", slug="datasheet")
        file.file.save("datasheet.pdf", ContentFile(b"%PDF-1.4 content"))

        response = client.get(reverse("lfs_file", args=[file.pk]))

        assert b"".join(response) == b"%PDF-1.4 content"
        assert response["Content-Disposition"] == 'attachment; filename="Datasheet"'

    def test_a_title_with_spaces_or_umlauts_reaches_the_browser_as_the_file_name(self, client):
        file = File.objects.create(title="Pflegeanleitung Öl", slug="oil")
        file.file.save("oil.pdf", ContentFile(b"%PDF-1.4"))

        response = client.get(reverse("lfs_file", args=[file.pk]))

        assert response["Content-Disposition"] == "attachment; filename*=utf-8''Pflegeanleitung%20%C3%96l"

    def test_an_unknown_file_is_not_found(self, client):
        assert client.get(reverse("lfs_file", args=[999])).status_code == 404
