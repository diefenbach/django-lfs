"""Products and their variants: what a variant inherits from its parent unless it has its own value (texts, prices,
dimensions, images, accessories, attachments, quantity field), how a variant is found by its options, prices with
tax, sale and base prices, categories and related products, stock, and the files that go when an image or file is
deleted."""

from decimal import Decimal

import io
import os
from types import SimpleNamespace

import pytest
from django.core.cache import cache
from django.db import connection
from django.core.files.base import ContentFile
from django.test.utils import CaptureQueriesContext
from PIL import Image as PILImage

from lfs.catalog.models import (
    Category,
    File,
    Image,
    Product,
    ProductAccessories,
    ProductAttachment,
    ProductPropertyValue,
    ProductsPropertiesRelation,
    Property,
    PropertyGroup,
    PropertyOption,
)
from lfs.catalog.settings import (
    CHOICES_NO,
    CHOICES_STANDARD,
    CHOICES_YES,
    PRODUCT_WITH_VARIANTS,
    PROPERTY_SELECT_FIELD,
    PROPERTY_TEXT_FIELD,
    PROPERTY_VALUE_TYPE_DISPLAY,
    PROPERTY_VALUE_TYPE_VARIANT,
    QUANTITY_FIELD_DECIMAL_1,
    QUANTITY_FIELD_DECIMAL_2,
    QUANTITY_FIELD_INTEGER,
    THUMBNAIL_SIZES,
    VARIANT,
)
from lfs.core.signals import product_changed
from lfs.tax.models import Tax

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("shop", "media_root")]


@pytest.fixture
def shirt():
    """A shirt (1.00, on sale for 0.50, 19 % tax) with variants by colour and size: "Red M" has its own values for
    everything, "Green L" none."""
    tax = Tax.objects.create(rate=19)
    shirt = Product.objects.create(
        name="Shirt",
        slug="shirt",
        sku="SHIRT",
        description="Shirt description",
        short_description="Shirt short",
        meta_keywords="Shirt keywords",
        meta_description="Shirt meta",
        tax=tax,
        price=1.0,
        for_sale_price=0.5,
        width=1,
        height=2,
        length=3,
        weight=4,
        active=True,
        sub_type=PRODUCT_WITH_VARIANTS,
    )
    colour = Property.objects.create(name="Colour", type=PROPERTY_SELECT_FIELD, position=20)
    size = Property.objects.create(name="Size", type=PROPERTY_SELECT_FIELD, position=10)
    red, green = (PropertyOption.objects.create(name=n, property=colour) for n in ("Red", "Green"))
    m, large = (PropertyOption.objects.create(name=n, property=size) for n in ("M", "L"))
    ProductsPropertiesRelation.objects.create(product=shirt, property=colour, position=1)
    ProductsPropertiesRelation.objects.create(product=shirt, property=size, position=2)

    red_m = Product.objects.create(
        name="Red M",
        slug="red-m",
        sku="SHIRT-RM",
        description="Red M description",
        short_description="Red M short",
        meta_keywords="Red M keywords",
        meta_description="Red M meta",
        price=2.0,
        for_sale_price=1.5,
        width=11,
        height=12,
        length=13,
        weight=14,
        sub_type=VARIANT,
        parent=shirt,
        active=True,
    )
    green_l = Product.objects.create(name="Green L", slug="green-l", sub_type=VARIANT, parent=shirt, active=True)
    for variant, options in ((red_m, (red, m)), (green_l, (green, large))):
        for option in options:
            ProductPropertyValue.objects.create(
                product=variant, property=option.property, value=str(option.pk), type=PROPERTY_VALUE_TYPE_VARIANT
            )
    return SimpleNamespace(
        product=shirt, red_m=red_m, green_l=green_l, colour=colour, size=size, red=red, green=green, m=m, large=large
    )


def reload(product: Product) -> Product:
    """The product as stored, without values cached on the instance."""
    cache.clear()
    return Product.objects.get(pk=product.pk)


def make_own(variant: Product, **fields) -> Product:
    Product.objects.filter(pk=variant.pk).update(**fields)
    return reload(variant)


class TestWhatAVariantInherits:
    @pytest.mark.parametrize(
        "method, switch, parents, own",
        [
            ("get_name", "active_name", "Shirt", "Red M"),
            ("get_sku", "active_sku", "SHIRT", "SHIRT-RM"),
            ("get_description", "active_description", "Shirt description", "Red M description"),
            ("get_short_description", "active_short_description", "Shirt short", "Red M short"),
            ("get_meta_keywords", "active_meta_keywords", "Shirt keywords", "Red M keywords"),
            ("get_meta_description", "active_meta_description", "Shirt meta", "Red M meta"),
            ("get_width", "active_dimensions", 1, 11),
            ("get_height", "active_dimensions", 2, 12),
            ("get_length", "active_dimensions", 3, 13),
            ("get_weight", "active_dimensions", 4, 14),
        ],
    )
    def test_the_parents_value_until_the_variant_uses_its_own(self, shirt, method, switch, parents, own):
        assert getattr(shirt.red_m, method)() == parents

        assert getattr(make_own(shirt.red_m, **{switch: True}), method)() == own

    def test_the_meta_title_takes_the_name_the_variant_shows(self, shirt):
        shirt.product.meta_title = "Buy <name>"
        shirt.product.save()
        variant = make_own(shirt.red_m, meta_title="<name> now")

        assert variant.get_meta_title() == "Buy Shirt"
        assert make_own(variant, active_meta_title=True).get_meta_title() == "Shirt now"
        assert make_own(variant, active_meta_title=True, active_name=True).get_meta_title() == "Red M now"

    def test_meta_keywords_and_description_fill_in_name_and_short_description(self, shirt):
        product = make_own(shirt.product, meta_keywords="<name>, <short-description>", meta_description="<name>!")

        assert (product.get_meta_keywords(), product.get_meta_description()) == ("Shirt, Shirt short", "Shirt!")

    def test_the_quantity_field_always_comes_from_the_parent(self, shirt):
        assert shirt.red_m.get_type_of_quantity_field() == QUANTITY_FIELD_INTEGER

        make_own(shirt.product, type_of_quantity_field=QUANTITY_FIELD_DECIMAL_1)

        assert reload(shirt.red_m).get_type_of_quantity_field() == QUANTITY_FIELD_DECIMAL_1

    def test_images_come_from_the_parent_until_the_variant_has_its_own(self, shirt):
        for n, owner in (
            (1, shirt.product),
            (2, shirt.product),
            (3, shirt.product),
            (4, shirt.red_m),
            (5, shirt.red_m),
        ):
            owner.images.add(Image.objects.create(title=f"Image {n}", position=n))

        def titles(images):
            return [i.title for i in images]

        assert (shirt.red_m.get_image().title, titles(shirt.red_m.get_sub_images())) == (
            "Image 1",
            ["Image 2", "Image 3"],
        )

        Image.objects.filter(title="Image 1").update(position=9)
        product_changed.send(shirt.product)
        assert titles(reload(shirt.product).get_images()) == ["Image 2", "Image 3", "Image 1"]

        variant = make_own(shirt.red_m, active_images=True)
        assert (variant.get_image().title, titles(variant.get_sub_images())) == ("Image 4", ["Image 5"])

    def test_accessories_come_from_the_parent_until_the_variant_has_its_own(self, shirt):
        tie, belt, hidden = (
            Product.objects.create(name=n, slug=n, active=n != "hidden") for n in ("tie", "belt", "hidden")
        )
        for position, accessory in enumerate((belt, tie, hidden)):
            ProductAccessories.objects.create(product=shirt.product, accessory=accessory, position=position)

        def accessories(product):
            return [pa.accessory.name for pa in product.get_accessories()]

        assert accessories(shirt.product) == accessories(shirt.red_m) == ["belt", "tie"]  # by position, only active

        variant = make_own(shirt.red_m, active_accessories=True)
        ProductAccessories.objects.create(product=variant, accessory=tie)
        assert accessories(variant) == ["tie"]
        assert shirt.green_l.has_accessories() is True

    def test_attachments_come_from_the_parent_until_the_variant_has_its_own(self, shirt):
        ProductAttachment.objects.create(title="Manual", product=shirt.product, position=20)
        ProductAttachment.objects.create(title="Datasheet", product=shirt.product, position=10)

        assert [a.title for a in shirt.red_m.get_attachments()] == ["Datasheet", "Manual"]

        ProductAttachment.objects.create(title="Red manual", product=shirt.red_m)
        assert [a.title for a in shirt.red_m.get_attachments()] == ["Red manual"]


class TestVariants:
    def option(self, shirt, prop, option) -> str:
        return f"0|{prop.pk}|{option.pk}"

    def test_a_variant_is_found_by_its_options_in_any_order(self, shirt):
        red, m = self.option(shirt, shirt.colour, shirt.red), self.option(shirt, shirt.size, shirt.m)

        assert shirt.product.get_variant([red, m]) == shirt.product.get_variant([m, red]) == shirt.red_m
        assert shirt.product.has_variant([self.option(shirt, shirt.colour, shirt.green), m]) is False

    def test_an_inactive_variant_is_only_found_when_asked_for(self, shirt):
        options = [self.option(shirt, shirt.colour, shirt.red), self.option(shirt, shirt.size, shirt.m)]
        Product.objects.filter(pk=shirt.red_m.pk).update(active=False)

        assert shirt.product.get_variant(list(options)) is None
        assert shirt.product.get_variant(list(options), only_active=False) == shirt.red_m

    def test_the_default_variant_is_the_chosen_one_or_else_an_active_one(self, shirt):
        Product.objects.filter(pk=shirt.green_l.pk).update(active=False)
        assert reload(shirt.product).get_default_variant() == shirt.red_m
        Product.objects.filter(pk=shirt.green_l.pk).update(active=True)
        cache.clear()
        assert set(shirt.product.get_variants()) == {shirt.red_m, shirt.green_l}

        product = make_own(shirt.product, default_variant=shirt.green_l)

        assert product.get_default_variant() == shirt.green_l
        assert Product.objects.create(name="Plain", slug="plain").get_default_variant() is None

    def test_without_a_chosen_one_the_default_variant_is_the_first_by_position(self):
        """Variants usually have no name of their own, so ordering them by name (the model's default) left the
        choice to the database and the shown price changed between requests (Höhne, 30.11.2026)."""
        fence = Product.objects.create(name="Fence", slug="fence", sub_type=PRODUCT_WITH_VARIANTS, active=True)
        for slug, position in (("fence-30", 30), ("fence-10", 10), ("fence-20", 20)):
            Product.objects.create(
                slug=slug, sub_type=VARIANT, parent=fence, variant_position=position, active=True, price=position
            )

        assert fence.get_default_variant().slug == "fence-10"

    def test_variants_at_the_same_position_are_ordered_by_name(self):
        fence = Product.objects.create(name="Fence", slug="fence", sub_type=PRODUCT_WITH_VARIANTS, active=True)
        for name in ("Fence M", "Fence L"):
            Product.objects.create(
                name=name, slug=name.lower().replace(" ", "-"), sub_type=VARIANT, parent=fence, active=True
            )

        assert fence.get_default_variant().name == "Fence L"

    def test_a_variant_knows_its_options(self, shirt):
        assert shirt.red_m.get_option(shirt.colour.pk) == str(shirt.red.pk)
        assert shirt.red_m.get_option(999) is None
        assert shirt.red_m.has_option(None, shirt.size, shirt.m) is True
        assert shirt.red_m.has_option(None, shirt.size, shirt.large) is False
        assert [(p["name"], p["value"]) for p in shirt.red_m.get_variant_properties()] == [
            ("Size", "M"),
            ("Colour", "Red"),
        ]

    def test_shows_the_properties_to_display_on_the_product_page(self, shirt):
        Property.objects.filter(pk=shirt.colour.pk).update(display_on_product=True)
        material = Property.objects.create(
            name="Material", type=PROPERTY_TEXT_FIELD, display_on_product=True, position=5
        )
        hidden = Property.objects.create(name="Hidden", type=PROPERTY_TEXT_FIELD, position=6)
        for prop, value in ((shirt.colour, str(shirt.red.pk)), (material, "Cotton"), (hidden, "Secret")):
            ProductPropertyValue.objects.create(
                product=shirt.product, property=prop, value=value, type=PROPERTY_VALUE_TYPE_DISPLAY
            )

        assert [(p["name"], p["value"]) for p in shirt.product.get_displayed_properties()] == [
            ("Material", "Cotton"),
            ("Colour", "Red"),
        ]

    def test_several_values_of_a_property_are_shown_once_joined_in_the_order_of_the_options(self, shirt):
        Property.objects.filter(pk=shirt.colour.pk).update(display_on_product=True)
        PropertyOption.objects.filter(pk=shirt.red.pk).update(position=2)
        PropertyOption.objects.filter(pk=shirt.green.pk).update(position=1)
        blue = PropertyOption.objects.create(name="Blue", property=shirt.colour, position=3)
        for option in (shirt.red, blue, shirt.green):
            ProductPropertyValue.objects.create(
                product=shirt.product, property=shirt.colour, value=str(option.pk), type=PROPERTY_VALUE_TYPE_DISPLAY
            )

        assert [(p["name"], p["value"], p["position"]) for p in shirt.product.get_displayed_properties()] == [
            ("Colour", "Green, Red, Blue", 20 * 1000 + 1),
        ]

    def test_values_of_a_property_in_two_groups_stay_apart(self, shirt):
        Property.objects.filter(pk=shirt.colour.pk).update(display_on_product=True)
        front, back = (PropertyGroup.objects.create(name=n) for n in ("Front", "Back"))
        for group, option in ((front, shirt.red), (back, shirt.green)):
            ProductPropertyValue.objects.create(
                product=shirt.product,
                property=shirt.colour,
                property_group=group,
                value=str(option.pk),
                type=PROPERTY_VALUE_TYPE_DISPLAY,
            )

        assert [(p["property_group"].name, p["value"]) for p in shirt.product.get_displayed_properties()] == [
            ("Back", "Green"),
            ("Front", "Red"),
        ]

    def test_the_value_of_a_deleted_option_is_left_out(self, shirt):
        Property.objects.filter(pk=shirt.colour.pk).update(display_on_product=True)
        for option in (shirt.red, shirt.green):
            ProductPropertyValue.objects.create(
                product=shirt.product, property=shirt.colour, value=str(option.pk), type=PROPERTY_VALUE_TYPE_DISPLAY
            )
        PropertyOption.objects.filter(pk=shirt.green.pk).delete()

        assert [(p["name"], p["value"]) for p in shirt.product.get_displayed_properties()] == [("Colour", "Red")]

    def test_a_property_whose_options_are_all_deleted_is_not_shown(self, shirt):
        Property.objects.filter(pk=shirt.colour.pk).update(display_on_product=True)
        ProductPropertyValue.objects.create(
            product=shirt.product, property=shirt.colour, value=str(shirt.red.pk), type=PROPERTY_VALUE_TYPE_DISPLAY
        )
        PropertyOption.objects.filter(pk=shirt.red.pk).delete()

        assert shirt.product.get_displayed_properties() == []

    def test_more_values_do_not_need_more_queries(self, shirt):
        Property.objects.filter(pk=shirt.colour.pk).update(display_on_product=True)

        def queries_with(number_of_values: int) -> int:
            ProductPropertyValue.objects.filter(product=shirt.product).delete()
            for i in range(number_of_values):
                option = PropertyOption.objects.create(name=f"Colour {i}", property=shirt.colour)
                ProductPropertyValue.objects.create(
                    product=shirt.product, property=shirt.colour, value=str(option.pk), type=PROPERTY_VALUE_TYPE_DISPLAY
                )
            product = reload(shirt.product)
            with CaptureQueriesContext(connection) as queries:
                product.get_displayed_properties()
            return len(queries)

        assert queries_with(5) == queries_with(1)


class TestPrices:
    def test_gross_net_and_tax_of_a_product_and_of_a_variant_with_its_own_price(self, shirt, request_):
        def prices(product):
            return (
                round(product.get_price_gross(request_), 2),
                round(product.get_price_net(request_), 2),
                round(product.get_tax(request_), 2),
            )

        assert prices(shirt.product) == prices(shirt.red_m) == (Decimal("1.00"), Decimal("0.84"), Decimal("0.16"))
        assert prices(make_own(shirt.red_m, active_price=True)) == (Decimal("2.00"), Decimal("1.68"), Decimal("0.32"))
        assert shirt.red_m.get_tax_rate(request_) == 19
        assert Product.objects.create(name="No tax", slug="no-tax", price=1).get_tax_rate(request_) == 0

    def test_a_product_on_sale_costs_the_sale_price_but_shows_the_standard_price(self, shirt, request_):
        product = make_own(shirt.product, for_sale=True)

        assert (product.get_price(request_), product.get_standard_price(request_)) == (0.5, 1.0)

    @pytest.mark.parametrize(
        "parent_on_sale, own_price, own_sale_price, standard, price",
        [
            (False, False, False, 1.0, 1.0),
            (False, False, True, 1.0, 1.0),
            (False, True, False, 2.0, 2.0),
            (False, True, True, 2.0, 2.0),
            (True, False, False, 1.0, 0.5),
            (True, False, True, 1.0, 1.5),
            (True, True, False, 2.0, 0.5),
            (True, True, True, 2.0, 1.5),
        ],
    )
    def test_the_price_of_a_variant(self, shirt, request_, parent_on_sale, own_price, own_sale_price, standard, price):
        make_own(shirt.product, for_sale=parent_on_sale)
        variant = make_own(shirt.red_m, active_price=own_price, active_for_sale_price=own_sale_price)

        assert (variant.get_standard_price(request_), variant.get_price(request_)) == (standard, price)

    @pytest.mark.parametrize(
        "parent_on_sale, setting, on_sale",
        [
            (True, CHOICES_STANDARD, True),
            (True, CHOICES_YES, True),
            (True, CHOICES_NO, False),
            (False, CHOICES_STANDARD, False),
            (False, CHOICES_YES, True),
            (False, CHOICES_NO, False),
        ],
    )
    def test_a_variant_is_on_sale_as_its_parent_unless_it_says_otherwise(self, shirt, parent_on_sale, setting, on_sale):
        make_own(shirt.product, for_sale=parent_on_sale)

        assert make_own(shirt.red_m, active_for_sale=setting).get_for_sale() is on_sale

    def test_the_base_price_is_the_price_per_base_amount(self, shirt, request_):
        def base(product):
            return tuple(
                round(f(request_), 2)
                for f in (product.get_base_price, product.get_base_price_net, product.get_base_price_gross)
            )

        assert base(shirt.product) == (0, 0, 0)

        product = make_own(shirt.product, base_price_amount=0.5)
        assert base(product) == base(reload(shirt.red_m)) == (Decimal("2.00"), Decimal("1.68"), Decimal("2.00"))

        variant = make_own(shirt.red_m, base_price_amount=0.25)
        assert base(variant) == (
            Decimal("2.00"),
            Decimal("1.68"),
            Decimal("2.00"),
        )  # the parent's amount, until the variant uses its own
        assert base(make_own(variant, active_base_price=True)) == (Decimal("4.00"), Decimal("3.36"), Decimal("4.00"))

        make_own(shirt.product, price_calculator="lfs.net_price.calculator.NetPriceCalculator")
        assert base(reload(variant)) == (Decimal("4.00"), Decimal("4.00"), Decimal("4.76"))
        assert base(make_own(variant, base_price_amount=0)) == (0, 0, 0)

    def test_an_accessory_costs_its_price_times_its_quantity(self, shirt, request_):
        tie = Product.objects.create(name="Tie", slug="tie", price=3, active=True)

        accessory = ProductAccessories.objects.create(product=shirt.product, accessory=tie, quantity=2)

        assert accessory.get_price(request_) == 6.0


class TestCategoriesAndRelations:
    def test_categories_with_or_without_their_parents(self, shirt):
        clothes = Category.objects.create(name="Clothes", slug="clothes")
        shirts = Category.objects.create(name="Shirts", slug="shirts", parent=clothes)
        sale = Category.objects.create(name="Sale", slug="sale")
        shirt.product.categories.set([shirts, sale])

        assert [c.name for c in shirt.red_m.get_categories()] == ["Shirts", "Sale"]
        assert [c.name for c in reload(shirt.red_m).get_categories(with_parents=True)] == ["Shirts", "Clothes", "Sale"]
        assert shirt.red_m.get_category() == shirts

        shirt.product.categories.clear()
        assert reload(shirt.red_m).get_category() is None

    def test_portlets_come_from_the_first_category_or_for_a_variant_from_its_parent(self, shirt):
        assert shirt.product.get_parent_for_portlets() is None
        sale = Category.objects.create(name="Sale", slug="sale")
        shirt.product.categories.set([sale])

        assert reload(shirt.product).get_parent_for_portlets() == sale
        assert shirt.red_m.get_parent_for_portlets() == shirt.product

    def test_related_products(self, shirt):
        tie = Product.objects.create(name="Tie", slug="tie", active=True)
        shirt.product.related_products.add(tie)

        assert list(shirt.product.get_related_products()) == [tie]
        assert (shirt.product.has_related_products(), tie.has_related_products()) == (True, False)


class TestStockAndQuantities:
    def test_selling_lowers_the_stock_only_where_it_is_managed(self, shirt):
        managed = make_own(shirt.product, manage_stock_amount=True, stock_amount=5)
        unmanaged = make_own(shirt.green_l, stock_amount=5)

        managed.decrease_stock_amount(2)
        unmanaged.decrease_stock_amount(2)

        assert (reload(managed).stock_amount, reload(unmanaged).stock_amount) == (3, 5)

    @pytest.mark.parametrize(
        "field, values",
        [
            (QUANTITY_FIELD_INTEGER, {1: 1, "2": 2, 2.7: 2, "A": 1, -3: 3}),
            (QUANTITY_FIELD_DECIMAL_1, {1: "1.0", "2.25": "2.2", "A": "1.0"}),
            (QUANTITY_FIELD_DECIMAL_2, {1: "1.0", "2.25": "2.25", "A": "1.0"}),
        ],
    )
    def test_quantities_are_shown_as_the_quantity_field_says(self, shirt, field, values):
        product = make_own(shirt.product, type_of_quantity_field=field)

        assert {given: product.get_clean_quantity(given) for given in values} == values

    @pytest.mark.parametrize(
        "field, given, expected",
        [
            (QUANTITY_FIELD_INTEGER, "2.7", "2.000000"),
            (QUANTITY_FIELD_DECIMAL_1, "2.5", "2.500000"),
            (QUANTITY_FIELD_DECIMAL_2, "-0.25", "0.250000"),
            (QUANTITY_FIELD_DECIMAL_2, "A", "1.000000"),
        ],
    )
    def test_a_clean_quantity_is_a_decimal_to_six_places(self, shirt, field, given, expected):
        """Callers multiply the quantity with Decimal prices, which fails with a float."""
        product = make_own(shirt.product, type_of_quantity_field=field)

        quantity = product.get_clean_quantity_value(given)

        assert (type(quantity), str(quantity)) == (Decimal, expected)

    def test_a_clean_quantity_keeps_digits_a_float_loses(self, shirt):
        product = make_own(shirt.product, type_of_quantity_field=QUANTITY_FIELD_DECIMAL_2)

        assert product.get_clean_quantity_value("0.1234564999999999999") == Decimal("0.123456")


class TestDeletingFiles:
    def test_deleting_an_image_deletes_it_and_its_thumbnails(self):
        data = io.BytesIO()
        PILImage.new("RGB", (500, 500), "red").save(data, "JPEG")
        image = Image(title="Photo")
        image.image.save("photo.jpg", ContentFile(data.getvalue()))
        base, ext = os.path.splitext(image.image.path)
        files = [image.image.path] + [f"{base}.{w}x{h}{ext}" for w, h in THUMBNAIL_SIZES]
        assert all(os.path.exists(f) for f in files)

        image.delete()

        assert not any(os.path.exists(f) for f in files)

    def test_a_shop_that_keeps_images_keeps_the_files_of_a_deleted_image(self, settings):
        settings.LFS_DELETE_IMAGES = False
        data = io.BytesIO()
        PILImage.new("RGB", (500, 500), "red").save(data, "JPEG")
        image = Image(title="Photo")
        image.image.save("photo.jpg", ContentFile(data.getvalue()))
        base, ext = os.path.splitext(image.image.path)
        files = [image.image.path] + [f"{base}.{w}x{h}{ext}" for w, h in THUMBNAIL_SIZES]

        image.delete()

        assert all(os.path.exists(f) for f in files)

    def test_deleting_the_image_file_skips_a_thumbnail_that_is_already_gone(self):
        data = io.BytesIO()
        PILImage.new("RGB", (500, 500), "red").save(data, "JPEG")
        image = Image(title="Photo")
        image.image.save("photo.jpg", ContentFile(data.getvalue()))
        base, ext = os.path.splitext(image.image.path)
        w, h = THUMBNAIL_SIZES[0]
        os.remove(f"{base}.{w}x{h}{ext}")
        path = image.image.path

        image.image.delete(save=False)

        assert not os.path.exists(path)
        assert not any(os.path.exists(f"{base}.{w}x{h}{ext}") for w, h in THUMBNAIL_SIZES)

    def test_a_thumbnail_that_cannot_be_deleted_is_logged(self, mocker, caplog):
        """The file system is the boundary here: it refuses to delete the thumbnails."""
        data = io.BytesIO()
        PILImage.new("RGB", (500, 500), "red").save(data, "JPEG")
        image = Image(title="Photo")
        image.image.save("photo.jpg", ContentFile(data.getvalue()))
        storage = image.image.storage
        delete = storage.delete

        def refuse_thumbnails(name):
            if "x" in os.path.basename(name).split(".")[-2]:
                raise PermissionError(name)
            delete(name)

        mocker.patch.object(storage, "delete", side_effect=refuse_thumbnails)
        path = image.image.path

        image.image.delete(save=False)

        assert not os.path.exists(path)
        assert [r for r in caplog.records if r.name == "lfs.core.fields.thumbs" and r.exc_info]

    def test_deleting_a_file_deletes_it(self):
        file = File.objects.create(title="Manual", slug="manual")
        file.file.save("manual.pdf", ContentFile(b"%PDF"))
        path = file.file.path

        file.delete()

        assert not os.path.exists(path)
