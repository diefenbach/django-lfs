"""Tabs that change or delete the images, attachments, variants, local properties or prices of one object only touch
that object's own: an id of another product's image or variant, of a global property, or of another method's price in
the posted form is ignored, so a crafted form cannot reach them."""

import pytest
from django.urls import reverse

from lfs.catalog.models import (
    Image,
    Product,
    ProductAttachment,
    ProductPropertyValue,
    ProductsPropertiesRelation,
    Property,
    PropertyOption,
)
from lfs.catalog.settings import PROPERTY_SELECT_FIELD, VARIANT
from lfs.payment.models import PaymentMethod, PaymentMethodPrice
from lfs.shipping.models import ShippingMethod, ShippingMethodPrice

pytestmark = pytest.mark.django_db


@pytest.fixture
def products(shop) -> tuple[Product, Product]:
    """The product being edited and another one."""
    return Product.objects.create(name="Lamp", slug="lamp"), Product.objects.create(name="Chair", slug="chair")


def tab(name: str, obj) -> str:
    """Return the URL of the management tab ``name`` of ``obj``."""
    return reverse(name, kwargs={"id": obj.id})


def test_images_tab_does_not_delete_another_products_image(manager, products):
    lamp, chair = products
    other = Image.objects.create(content=chair, title="chair.jpg")

    manager.post(
        tab("lfs_manage_product_images", lamp), {"action": "update", f"delete-{other.id}": "1", "confirmed": "1"}
    )

    assert Image.objects.filter(pk=other.pk).exists()


def test_images_tab_does_not_change_another_products_image(manager, products):
    lamp, chair = products
    other = Image.objects.create(content=chair, title="chair.jpg")

    manager.post(tab("lfs_manage_product_images", lamp), {"action": "update", f"title-{other.id}": "hacked"})

    other.refresh_from_db()
    assert other.title == "chair.jpg"


def test_images_tab_still_deletes_the_products_own_image(manager, products):
    lamp, _ = products
    own = Image.objects.create(content=lamp, title="lamp.jpg")

    manager.post(
        tab("lfs_manage_product_images", lamp), {"action": "update", f"delete-{own.id}": "1", "confirmed": "1"}
    )

    assert not Image.objects.filter(pk=own.pk).exists()


def test_attachments_tab_does_not_delete_another_products_attachment(manager, products):
    lamp, chair = products
    other = ProductAttachment.objects.create(product=chair, title="chair.pdf")

    manager.post(
        tab("lfs_manage_product_attachments", lamp), {"action": "update", f"delete-{other.id}": "1", "confirmed": "1"}
    )

    assert ProductAttachment.objects.filter(pk=other.pk).exists()


@pytest.mark.parametrize(
    "method_model,price_model,url_name,fk",
    [
        (PaymentMethod, PaymentMethodPrice, "lfs_manage_payment_method_prices", "payment_method"),
        (ShippingMethod, ShippingMethodPrice, "lfs_manage_shipping_method_prices", "shipping_method"),
    ],
    ids=["payment", "shipping"],
)
class TestPricesOfAnotherMethod:
    def test_are_not_deleted(self, manager, method_model, price_model, url_name: str, fk: str):
        edited, other_method = method_model.objects.create(name="A"), method_model.objects.create(name="B")
        other = price_model.objects.create(**{fk: other_method}, price=3.0)

        manager.post(tab(url_name, edited), {"action": "delete", f"delete-{other.id}": "on"})

        assert price_model.objects.filter(pk=other.pk).exists()

    def test_are_not_changed(self, manager, method_model, price_model, url_name: str, fk: str):
        edited, other_method = method_model.objects.create(name="A"), method_model.objects.create(name="B")
        other = price_model.objects.create(**{fk: other_method}, price=3.0)

        manager.post(tab(url_name, edited), {"action": "update", f"price-{other.id}": "0"})

        other.refresh_from_db()
        assert other.price == 3.0


def variant_of(product: Product, name: str = "Variant") -> Product:
    """Create a variant of ``product``."""
    return Product.objects.create(name=name, slug=f"{product.slug}-variant", parent=product, sub_type=VARIANT)


def local_property_of(product: Product) -> Property:
    """Create a local select property of ``product`` with one option."""
    prop = Property.objects.create(name="Size", title="Size", type=PROPERTY_SELECT_FIELD, local=True)
    ProductsPropertiesRelation.objects.create(product=product, property=prop, position=1)
    PropertyOption.objects.create(name="M", property=prop)
    return prop


def messages_in(response) -> list[str]:
    """Return the texts of the messages shown in ``response``."""
    return [str(m) for m in response.context["messages"]]


class TestVariantsTab:
    def test_does_not_delete_another_products_variant(self, manager, products):
        lamp, chair = products
        other = variant_of(chair)

        manager.post(tab("lfs_manage_product_variants", lamp), {"action": "delete", f"delete-{other.id}": "1"})

        assert Product.objects.filter(pk=other.pk).exists()

    def test_does_not_delete_another_product(self, manager, products):
        lamp, chair = products

        manager.post(tab("lfs_manage_product_variants", lamp), {"action": "delete", f"delete-{chair.id}": "1"})

        assert Product.objects.filter(pk=chair.pk).exists()

    def test_does_not_change_another_products_variant(self, manager, products):
        lamp, chair = products
        other = variant_of(chair)

        manager.post(
            tab("lfs_manage_product_variants", lamp),
            {"action": "update", f"variant-{other.id}": "1", f"name-{other.id}": "hacked"},
        )

        other.refresh_from_db()
        assert other.name == "Variant"

    def test_does_not_set_the_property_values_of_another_products_variant(self, manager, products):
        lamp, chair = products
        other = variant_of(chair)
        size = local_property_of(chair)

        manager.post(
            tab("lfs_manage_product_variants", lamp),
            {"action": "update", f"property-{other.id}|0|{size.id}": str(size.options.get().id)},
        )

        assert not ProductPropertyValue.objects.filter(product=other).exists()

    def test_does_not_make_another_products_variant_the_default(self, manager, products):
        lamp, chair = products
        other = variant_of(chair)

        manager.post(tab("lfs_manage_product_variants", lamp), {"action": "update", "default_variant": str(other.id)})

        lamp.refresh_from_db()
        assert lamp.default_variant_id is None

    def test_does_not_delete_a_global_property(self, manager, products):
        lamp, _ = products
        colour = Property.objects.create(name="Colour", title="Colour", type=PROPERTY_SELECT_FIELD)

        response = manager.post(
            tab("lfs_manage_product_variants", lamp), {"action": "delete_local_property", "property_id": colour.id}
        )

        assert Property.objects.filter(pk=colour.pk).exists()
        assert messages_in(response) == ["Invalid property."]

    def test_does_not_delete_another_products_local_property(self, manager, products):
        lamp, chair = products
        size = local_property_of(chair)

        response = manager.post(
            tab("lfs_manage_product_variants", lamp), {"action": "delete_local_property", "property_id": size.id}
        )

        assert Property.objects.filter(pk=size.pk).exists()
        assert messages_in(response) == ["Invalid property."]

    def test_does_not_delete_an_option_of_a_global_property(self, manager, products):
        lamp, _ = products
        colour = Property.objects.create(name="Colour", title="Colour", type=PROPERTY_SELECT_FIELD)
        red = PropertyOption.objects.create(name="Red", property=colour)

        response = manager.post(
            tab("lfs_manage_product_variants", lamp), {"action": "delete_local_property_option", "option_id": red.id}
        )

        assert PropertyOption.objects.filter(pk=red.pk).exists()
        assert messages_in(response) == ["Invalid option."]

    def test_does_not_delete_an_option_of_another_products_local_property(self, manager, products):
        lamp, chair = products
        medium = local_property_of(chair).options.get()

        response = manager.post(
            tab("lfs_manage_product_variants", lamp), {"action": "delete_local_property_option", "option_id": medium.id}
        )

        assert PropertyOption.objects.filter(pk=medium.pk).exists()
        assert messages_in(response) == ["Invalid option."]

    def test_does_not_add_an_option_to_a_global_property(self, manager, products):
        lamp, _ = products
        colour = Property.objects.create(name="Colour", title="Colour", type=PROPERTY_SELECT_FIELD)

        response = manager.post(
            tab("lfs_manage_product_variants", lamp),
            {"action": "add_local_property_option", "property_id": colour.id, "option_names": "Red"},
        )

        assert not colour.options.exists()
        assert messages_in(response) == ["Invalid property."]

    def test_does_not_add_an_option_to_another_products_local_property(self, manager, products):
        lamp, chair = products
        size = local_property_of(chair)

        response = manager.post(
            tab("lfs_manage_product_variants", lamp),
            {"action": "add_local_property_option", "property_id": size.id, "option_names": "XL"},
        )

        assert [o.name for o in size.options.all()] == ["M"]
        assert messages_in(response) == ["Invalid property."]

    def test_still_adds_options_to_the_products_own_local_property(self, manager, products):
        lamp, _ = products
        size = local_property_of(lamp)

        response = manager.post(
            tab("lfs_manage_product_variants", lamp),
            {"action": "add_local_property_option", "property_id": size.id, "option_names": "L, XL"},
        )

        assert [o.name for o in size.options.order_by("position")] == ["M", "L", "XL"]
        assert messages_in(response) == ["Option has been added."]

    def test_does_not_move_a_global_property(self, manager, products):
        lamp, _ = products
        size = local_property_of(lamp)
        colour = Property.objects.create(name="Colour", title="Colour", type=PROPERTY_SELECT_FIELD)
        ProductsPropertiesRelation.objects.create(product=lamp, property=colour, position=2)

        response = manager.post(
            tab("lfs_manage_product_variants", lamp),
            {"action": "move_local_property", "property_id": colour.id, "direction": "up"},
        )

        assert list(lamp.productsproperties.order_by("position").values_list("property", flat=True)) == [
            size.id,
            colour.id,
        ]
        assert messages_in(response) == ["Invalid property."]

    def test_does_not_move_another_products_local_property(self, manager, products):
        lamp, chair = products
        size = local_property_of(chair)

        response = manager.post(
            tab("lfs_manage_product_variants", lamp),
            {"action": "move_local_property", "property_id": size.id, "direction": "up"},
        )

        assert messages_in(response) == ["Invalid property."]

    def test_still_moves_the_products_own_local_property(self, manager, products):
        lamp, _ = products
        size = local_property_of(lamp)
        weight = Property.objects.create(name="Weight", title="Weight", type=PROPERTY_SELECT_FIELD, local=True)
        ProductsPropertiesRelation.objects.create(product=lamp, property=weight, position=2)

        manager.post(
            tab("lfs_manage_product_variants", lamp),
            {"action": "move_local_property", "property_id": weight.id, "direction": "up"},
        )

        assert list(lamp.productsproperties.order_by("position").values_list("property", flat=True)) == [
            weight.id,
            size.id,
        ]

    def test_does_not_add_a_variant_with_an_option_of_another_property(self, manager, products):
        lamp, _ = products
        size = local_property_of(lamp)
        colour = Property.objects.create(name="Colour", title="Colour", type=PROPERTY_SELECT_FIELD)
        red = PropertyOption.objects.create(name="Red", property=colour)

        response = manager.post(
            tab("lfs_manage_product_variants", lamp), {"action": "add_variants", f"property_0_{size.id}": red.id}
        )

        assert not lamp.variants.exists()
        assert messages_in(response) == ["Invalid option."]
