# coding: utf-8

import os

from django.contrib.sessions.backends.file import SessionStore
from django.contrib.auth.models import AnonymousUser
from django.test import TestCase
from django.core.files.base import ContentFile

from django.utils.encoding import force_str
from lfs.catalog.settings import CHOICES_YES
from lfs.catalog.settings import CHOICES_STANDARD
from lfs.catalog.settings import CHOICES_NO
from lfs.catalog.settings import PRODUCT_WITH_VARIANTS, VARIANT
from lfs.catalog.settings import PROPERTY_SELECT_FIELD
from lfs.catalog.settings import PROPERTY_TEXT_FIELD
from lfs.catalog.settings import PROPERTY_VALUE_TYPE_DISPLAY
from lfs.catalog.settings import PROPERTY_VALUE_TYPE_VARIANT
from lfs.catalog.settings import QUANTITY_FIELD_INTEGER
from lfs.catalog.settings import QUANTITY_FIELD_DECIMAL_1
from lfs.catalog.settings import QUANTITY_FIELD_DECIMAL_2
from lfs.catalog.settings import STANDARD_PRODUCT
from lfs.catalog.settings import THUMBNAIL_SIZES
from lfs.catalog.settings import LIST
from lfs.catalog.models import Category
from lfs.catalog.models import File
from lfs.catalog.models import Image
from lfs.catalog.models import Product
from lfs.catalog.models import Property
from lfs.catalog.models import PropertyOption
from lfs.catalog.models import ProductAccessories
from lfs.catalog.models import ProductPropertyValue
from lfs.catalog.models import ProductsPropertiesRelation
from lfs.catalog.models import ProductAttachment
from lfs.core.signals import product_changed
from lfs.tax.models import Tax
from lfs.tests.utils import RequestFactory


class ProductTestCase(TestCase):
    """Tests attributes and methods of Products"""

    fixtures = ["lfs_shop.xml"]

    def setUp(self):
        """ """
        self.request = RequestFactory().get("/")
        self.request.session = SessionStore()
        self.request.user = AnonymousUser()

        # Create a tax
        self.t1 = Tax.objects.create(rate=19.0)

        # A product with properties and variants
        self.p1 = Product.objects.create(
            name="Product 1",
            slug="product-1",
            sku="SKU P1",
            description="Description",
            short_description="Short description product 1",
            meta_description="Meta description product 1",
            meta_keywords="Meta keywords product 1",
            tax=self.t1,
            price=1.0,
            for_sale_price=0.5,
            stock_amount=2,
            width=1.0,
            height=2.0,
            length=3.0,
            weight=4.0,
            active=True,
        )

        # TODO_5: Creating a PRODUCT_WITH_VARIANTS with .create method is not possible atm (because the save method is overridden)
        # and filtering is not possible before the product is saved.
        self.p1.sub_type = PRODUCT_WITH_VARIANTS
        self.p1.save()

        # Products without properties and variants
        self.p2 = Product.objects.create(name="Product 2", slug="product-2", active=True)
        self.p3 = Product.objects.create(name="Product 3", slug="product-3", active=True)

        # Create a size property with two options
        self.size = size = Property.objects.create(name="Size", type=PROPERTY_SELECT_FIELD, position=10)
        self.l = PropertyOption.objects.create(name="L", property=size)
        self.m = PropertyOption.objects.create(name="M", property=size)

        # Create a color property with two options
        self.color = color = Property.objects.create(name="Color", type=PROPERTY_SELECT_FIELD, position=20)
        self.red = PropertyOption.objects.create(name="Red", property=color)
        self.green = PropertyOption.objects.create(name="Green", property=color)

        # Associate product "p1" with the properties
        ProductsPropertiesRelation.objects.create(product=self.p1, property=color, position=1)
        ProductsPropertiesRelation.objects.create(product=self.p1, property=size, position=2)

        # Add a variant with color = red, size = m
        self.v1 = Product.objects.create(
            name="Variant 1",
            slug="variant-1",
            sku="SKU V1",
            description="This is the description of variant 1",
            meta_description="Meta description of variant 1",
            meta_keywords="Meta keywords variant 1",
            sub_type=VARIANT,
            price=2.0,
            for_sale_price=1.5,
            parent=self.p1,
            width=11.0,
            height=12.0,
            length=13.0,
            weight=14.0,
            active=True,
        )

        self.ppv_color_red = ProductPropertyValue.objects.create(
            product=self.v1, property=self.color, value=self.red.id, type=PROPERTY_VALUE_TYPE_VARIANT
        )
        self.ppv_size_m = ProductPropertyValue.objects.create(
            product=self.v1, property=self.size, value=self.m.id, type=PROPERTY_VALUE_TYPE_VARIANT
        )

        # Add a variant with color = green, size = l
        self.v2 = Product.objects.create(
            name="Variant 2", slug="variant-2", sub_type=VARIANT, parent=self.p1, active=True
        )
        self.ppv_color_green = ProductPropertyValue.objects.create(
            product=self.v2, property=color, value=self.green.id, type=PROPERTY_VALUE_TYPE_VARIANT
        )
        self.ppv_size_l = ProductPropertyValue.objects.create(
            product=self.v2, property=size, value=self.l.id, type=PROPERTY_VALUE_TYPE_VARIANT
        )

        # Add related products to p1
        self.p1.related_products.add(self.p2, self.p3)
        self.p1.save()

        # Assign accessories to products
        self.pa_1_2 = ProductAccessories.objects.create(product=self.p1, accessory=self.p2, position=1)
        self.pa_1_3 = ProductAccessories.objects.create(product=self.p1, accessory=self.p3, position=2)

        self.pa_2_1 = ProductAccessories.objects.create(product=self.p2, accessory=self.p1, position=1)
        self.pa_2_3 = ProductAccessories.objects.create(product=self.p2, accessory=self.p3, position=2)

        self.pa_3_1 = ProductAccessories.objects.create(product=self.p3, accessory=self.p1, position=1)
        self.pa_3_2 = ProductAccessories.objects.create(product=self.p3, accessory=self.p2, position=2)

        # Create some categories
        self.c1 = Category.objects.create(name="Category 1", slug="category-1")
        self.c11 = Category.objects.create(name="Category 11", slug="category-11", parent=self.c1)
        self.c111 = Category.objects.create(name="Category 111", slug="category-111", parent=self.c11)
        self.c2 = Category.objects.create(name="Category 2", slug="category-2")

        # Assign products to categories. Note: p2 has two top level categories
        self.c111.products.set([self.p1, self.p2])
        self.c2.products.set([self.p2])

        # Create some dummy images
        self.i1 = Image.objects.create(title="Image 1", position=1)
        self.i2 = Image.objects.create(title="Image 2", position=2)
        self.i3 = Image.objects.create(title="Image 3", position=3)
        self.i4 = Image.objects.create(title="Image 4", position=1)
        self.i5 = Image.objects.create(title="Image 5", position=2)

        # Assign images to product
        self.p1.images.add(self.i1, self.i2, self.i3)

        # Assign images to variant
        self.v1.images.add(self.i4, self.i5)

        # setup attachments test stuff
        self.setupAttachments()

    def test_defaults(self):
        """Tests the default value after a product has been created"""
        p = Product.objects.create(name="Product", slug="product", sku="4711", price=42.0)

        self.assertEqual(p.name, "Product")
        self.assertEqual(p.slug, "product")
        self.assertEqual(p.sku, "4711")
        self.assertEqual(p.price, 42.0)
        self.assertEqual(p.effective_price, 42.0)
        self.assertEqual(p.short_description, "")
        self.assertEqual(p.description, "")
        self.assertEqual(len(p.images.all()), 0)

        self.assertEqual(p.meta_title, "<name>")
        self.assertEqual(p.meta_description, "")
        self.assertEqual(p.meta_keywords, "")

        self.assertEqual(len(p.related_products.all()), 0)
        self.assertEqual(len(p.accessories.all()), 0)

        self.assertEqual(p.for_sale, False)
        self.assertEqual(p.for_sale_price, 0.0)
        self.assertEqual(p.active, False)

        self.assertEqual(p.deliverable, True)
        self.assertEqual(p.manual_delivery_time, False)
        self.assertEqual(p.delivery_time, None)
        self.assertEqual(p.order_time, None)
        self.assertEqual(p.ordered_at, None)
        self.assertEqual(p.manage_stock_amount, False)
        self.assertEqual(p.stock_amount, 0)

        self.assertEqual(p.weight, 0)
        self.assertEqual(p.height, 0)
        self.assertEqual(p.length, 0)
        self.assertEqual(p.width, 0)

        self.assertEqual(p.tax, None)
        self.assertEqual(p.sub_type, STANDARD_PRODUCT)

        self.assertEqual(p.default_variant, None)
        self.assertEqual(p.variants_display_type, LIST)

        self.assertEqual(p.parent, None)
        self.assertEqual(p.active_name, False)
        self.assertEqual(p.active_sku, False)
        self.assertEqual(p.active_short_description, False)
        self.assertEqual(p.active_description, False)
        self.assertEqual(p.active_price, False)
        self.assertEqual(p.active_images, False)
        self.assertEqual(p.active_related_products, False)
        self.assertEqual(p.active_accessories, False)
        self.assertEqual(p.active_meta_description, False)
        self.assertEqual(p.active_meta_keywords, False)

    def test_content_type(self):
        self.assertEqual(self.p1.content_type, "product")

    def test_decrease_stock_amount(self):
        """Tests the decreasing of the stock amount"""
        # By default the stock amount is not managed by LFS and the stock
        # amount is not decrease when a product has been sold.
        self.p1.decrease_stock_amount(1)
        self.assertEqual(self.p1.stock_amount, 2)

        # Now we add the management of the stock amount
        self.p1.manage_stock_amount = True
        self.p1.save()

        # We try to decrease the stock amount ...
        self.p1.decrease_stock_amount(1)
        self.p1.refresh_from_db()

        # ... but as the stock amount is not managed by LFS any more we have
        # still 1 in the stock.
        self.assertEqual(self.p1.stock_amount, 1)

    def test_has_accessories(self):
        self.assertEqual(self.p1.has_accessories(), True)
        self.assertEqual(self.p2.has_accessories(), True)
        self.assertEqual(self.p3.has_accessories(), True)

        self.p1.accessories.clear()

        self.assertEqual(self.p1.has_accessories(), False)
        self.assertEqual(self.p2.has_accessories(), True)
        self.assertEqual(self.p3.has_accessories(), True)

        self.p2.accessories.clear()

        self.assertEqual(self.p1.has_accessories(), False)
        self.assertEqual(self.p2.has_accessories(), False)
        self.assertEqual(self.p3.has_accessories(), True)

        self.p3.accessories.clear()

        self.assertEqual(self.p1.has_accessories(), False)
        self.assertEqual(self.p2.has_accessories(), False)
        self.assertEqual(self.p3.has_accessories(), False)

    def test_get_accessories(self):
        """Tests the get_accessories method. Takes into account the retrieving
        of accessories in the correct order. Tests also the inheritance of
        accessories for variant.
        """
        names = [a.accessory.name for a in self.p1.get_accessories()]
        self.assertEqual(names, ["Product 2", "Product 3"])

        # By default the variant has the same accessory as the parent product
        names = [a.accessory.name for a in self.v1.get_accessories()]
        self.assertEqual(names, ["Product 2", "Product 3"])

        # Now we change the position
        self.pa_1_2.position = 3
        self.pa_1_2.save()

        # The order has been changed
        names = [a.accessory.name for a in self.p1.get_accessories()]
        self.assertEqual(names, ["Product 3", "Product 2"])

        # Also for the variant of course
        names = [a.accessory.name for a in self.v1.get_accessories()]
        self.assertEqual(names, ["Product 3", "Product 2"])

        # Now we assign own accessories for the variant
        self.v1.active_accessories = True
        self.v1.save()

        # We assign the same products but in another order
        ProductAccessories.objects.create(product=self.v1, accessory=self.p2, position=1)
        ProductAccessories.objects.create(product=self.v1, accessory=self.p3, position=2)

        names = [a.accessory.name for a in self.v1.get_accessories()]
        self.assertEqual(names, ["Product 2", "Product 3"])

        # Now we test quickly the other products
        names = [a.accessory.name for a in self.p2.get_accessories()]
        self.assertEqual(names, ["Product 1", "Product 3"])

        names = [a.accessory.name for a in self.p3.get_accessories()]
        self.assertEqual(names, ["Product 1", "Product 2"])

    def test_get_category(self):
        """ """
        # Note: p1 has category c111; p2 has c111 and c2 (s. above)
        self.assertEqual(self.p1.get_category(), self.c111)
        self.assertEqual(self.p2.get_category(), self.c111)

        self.c111.products.remove(self.p1)
        self.assertEqual(self.p1.get_category(), None)

        self.c111.products.remove(self.p2)
        self.assertEqual(self.p2.get_category(), self.c2)

        self.c2.products.remove(self.p2)
        self.assertEqual(self.p2.get_category(), None)

    def test_get_categories(self):
        """ """
        # Get categories without parents (implicit)
        names = [c.name for c in self.p1.get_categories()]
        self.assertEqual(names, ["Category 111"])

        # Get categories without parents (explicit)
        names = [c.name for c in self.p1.get_categories(with_parents=False)]
        self.assertEqual(names, ["Category 111"])

        # Get categories with parents
        names = [c.name for c in self.p1.get_categories(with_parents=True)]
        self.assertEqual(names, ["Category 111", "Category 11", "Category 1"])

        # Now the same for Product 2 which has two categories
        # Get categories without parents (implicit)
        names = [c.name for c in self.p2.get_categories()]
        self.assertEqual(names, ["Category 111", "Category 2"])

        # Get categories without parents (explicit)
        names = [c.name for c in self.p2.get_categories(with_parents=False)]
        self.assertEqual(names, ["Category 111", "Category 2"])

        # Get categories with parents
        names = [c.name for c in self.p2.get_categories(with_parents=True)]
        self.assertEqual(names, ["Category 111", "Category 11", "Category 1", "Category 2"])

    def test_get_description(self):
        """ """
        # Test product
        self.assertEqual(self.p1.get_description(), "Description")

        # Test variant. By default the description of a variant is inherited
        # from parent product.
        self.assertEqual(self.v1.get_description(), "Description")

        # Now we switch to active description.
        self.v1.active_description = True
        self.v1.save()

        # Now we get the description of the variant
        self.assertEqual(self.v1.get_description(), "This is the description of variant 1")

    def test_get_image(self):
        """ """
        image = self.p1.get_image()
        self.assertEqual(image.title, "Image 1")

        # We change the position of the image
        self.i1.position = 5
        self.i1.save()

        # We have to sent product_changed in order to refresh cache
        product_changed.send(self.p1)

        # We get another main images
        image = self.p1.get_image()
        self.assertEqual(image.title, "Image 2")

        # By default variants inherit images of parent product
        image = self.v1.get_image()
        self.assertEqual(image.title, "Image 2")

        # Switch to own images
        self.v1.active_images = True
        self.v1.save()

        # We get the image of the variant now
        image = self.v1.get_image()
        self.assertEqual(image.title, "Image 4")

    def test_get_images(self):
        """ """
        titles = [i.title for i in self.p1.get_images()]
        self.assertEqual(titles, ["Image 1", "Image 2", "Image 3"])

        # We change the position of the image
        self.i1.position = 5
        self.i1.save()

        # We have to sent product_changed in order to refresh cache
        product_changed.send(self.p1)

        # We get another order of the images
        titles = [i.title for i in self.p1.get_images()]
        self.assertEqual(titles, ["Image 2", "Image 3", "Image 1"])

        # By default variants inherit images of parent product
        titles = [i.title for i in self.v1.get_images()]
        self.assertEqual(titles, ["Image 2", "Image 3", "Image 1"])

        # Switch to own images
        self.v1.active_images = True
        self.v1.save()

        # We get the images of the variant now
        titles = [i.title for i in self.v1.get_images()]
        self.assertEqual(titles, ["Image 4", "Image 5"])

    def test_get_sub_images(self):
        """ """
        titles = [i.title for i in self.p1.get_sub_images()]
        self.assertEqual(titles, ["Image 2", "Image 3"])

        # We change the position of the image
        self.i1.position = 5
        self.i1.save()

        # We have to sent product_changed in order to refresh cache
        product_changed.send(self.p1)

        # We get another order of the images
        titles = [i.title for i in self.p1.get_sub_images()]
        self.assertEqual(titles, ["Image 3", "Image 1"])

        # By default variants inherit images of parent product
        titles = [i.title for i in self.p1.get_sub_images()]
        self.assertEqual(titles, ["Image 3", "Image 1"])

        # Switch to own images
        self.v1.active_images = True
        self.v1.save()

        # We get the images of the variant now
        titles = [i.title for i in self.v1.get_sub_images()]
        self.assertEqual(titles, ["Image 5"])

    def test_get_meta_title_1(self):
        """Tests the correct return of meta title, foremost the replacement
        of LFS specific tag <name>.
        """
        self.p1.meta_title = "T1 T2"
        self.assertEqual(self.p1.get_meta_title(), "T1 T2")

        self.p1.meta_title = "<name> T1 T2"
        self.assertEqual(self.p1.get_meta_title(), "Product 1 T1 T2")

        self.p1.meta_title = "T1 <name> T2"
        self.assertEqual(self.p1.get_meta_title(), "T1 Product 1 T2")

        self.p1.meta_title = "T1 T2 <name>"
        self.assertEqual(self.p1.get_meta_title(), "T1 T2 Product 1")

    def test_get_meta_title_2(self):
        """Same as 1 for variants."""
        self.v1.meta_title = "<name> V1 V2"
        self.p1.meta_title = "<name> T1 T2"
        self.assertEqual(self.v1.get_meta_title(), "Product 1 T1 T2")

        self.v1.active_meta_title = True
        self.assertEqual(self.v1.get_meta_title(), "Product 1 V1 V2")

        # Note: it takes the name of the product as the title of the variant
        # is not acitve yet
        self.v1.active_meta_title = True
        self.assertEqual(self.v1.get_meta_title(), "Product 1 V1 V2")

        # Now take the name of the variant
        self.v1.active_name = True
        self.assertEqual(self.v1.get_meta_title(), "Variant 1 V1 V2")

    def test_get_meta_keywords_1(self):
        """Tests the correct return of meta keywords, foremost the replacement
        of LFS specific tags <name> and <short-description> for the meta fields.
        """
        self.p1.meta_keywords = "KW1 KW2 KW3"
        self.p1.save()
        self.assertEqual(self.p1.get_meta_keywords(), "KW1 KW2 KW3")

        # Test including of the name
        self.p1.meta_keywords = "<name> KW1 KW2 KW3"
        self.p1.save()
        self.assertEqual(self.p1.get_meta_keywords(), "Product 1 KW1 KW2 KW3")

        self.p1.meta_keywords = "KW1 <name> KW2 KW3"
        self.p1.save()
        self.assertEqual(self.p1.get_meta_keywords(), "KW1 Product 1 KW2 KW3")

        self.p1.meta_keywords = "KW1 KW2 KW3 <name>"
        self.p1.save()
        self.assertEqual(self.p1.get_meta_keywords(), "KW1 KW2 KW3 Product 1")

        self.p1.meta_keywords = "<name>"
        self.p1.save()
        self.assertEqual(self.p1.get_meta_keywords(), "Product 1")

        # Test including of the description
        self.p1.meta_keywords = "<short-description> KW1 KW2 KW3"
        self.p1.save()
        self.assertEqual(self.p1.get_meta_keywords(), "Short description product 1 KW1 KW2 KW3")

        self.p1.meta_keywords = "KW1 <short-description> KW2 KW3"
        self.p1.save()
        self.assertEqual(self.p1.get_meta_keywords(), "KW1 Short description product 1 KW2 KW3")

        self.p1.meta_keywords = "KW1 KW2 KW3 <short-description>"
        self.p1.save()
        self.assertEqual(self.p1.get_meta_keywords(), "KW1 KW2 KW3 Short description product 1")

        self.p1.meta_keywords = "<short-description>"
        self.p1.save()
        self.assertEqual(self.p1.get_meta_keywords(), "Short description product 1")

    def test_get_meta_keywords_2(self):
        """ """
        # Test product
        self.assertEqual(self.p1.get_meta_keywords(), "Meta keywords product 1")

        # Test variant. By default the meta keywords of a variant is inherited
        # from parent product.
        self.assertEqual(self.v1.get_meta_keywords(), "Meta keywords product 1")

        # Now we switch to active meta keywords.
        self.v1.active_meta_keywords = True
        self.v1.save()

        # Now we get the meta keywords of the variant
        self.assertEqual(self.v1.get_meta_keywords(), "Meta keywords variant 1")

    def test_get_meta_description_1(self):
        """Tests the correct return of meta description, foremost the replacement
        of LFS specific tags <name> and <short-description> for the meta fields.
        """
        self.p1.meta_description = "Meta description"
        self.p1.save()
        self.assertEqual(self.p1.get_meta_description(), "Meta description")

        # Test the including of name
        self.p1.meta_description = "<name> Meta description"
        self.p1.save()
        self.assertEqual(self.p1.get_meta_description(), "Product 1 Meta description")

        self.p1.meta_description = "Meta <name> description"
        self.p1.save()
        self.assertEqual(self.p1.get_meta_description(), "Meta Product 1 description")

        self.p1.meta_description = "Meta description <name>"
        self.p1.save()
        self.assertEqual(self.p1.get_meta_description(), "Meta description Product 1")

        self.p1.meta_description = "<name>"
        self.p1.save()
        self.assertEqual(self.p1.get_meta_description(), "Product 1")

        # Test the including of short description
        self.p1.meta_description = "<short-description> Meta description"
        self.p1.save()
        self.assertEqual(self.p1.get_meta_description(), "Short description product 1 Meta description")

        self.p1.meta_description = "Meta <short-description> description"
        self.p1.save()
        self.assertEqual(self.p1.get_meta_description(), "Meta Short description product 1 description")

        self.p1.meta_description = "Meta description <short-description>"
        self.p1.save()
        self.assertEqual(self.p1.get_meta_description(), "Meta description Short description product 1")

        self.p1.meta_description = "<short-description>"
        self.p1.save()
        self.assertEqual(self.p1.get_meta_description(), "Short description product 1")

    def test_get_meta_description_2(self):
        """ """
        # Test product
        self.assertEqual(self.p1.get_meta_description(), "Meta description product 1")

        # Test variant. By default the meta description of a variant is
        # inherited from parent product.
        self.assertEqual(self.v1.get_meta_description(), "Meta description product 1")

        # Now we switch to active meta description.
        self.v1.active_meta_description = True
        self.v1.save()

        # Now we get the meta description of the variant
        self.assertEqual(self.v1.get_meta_description(), "Meta description of variant 1")

    def test_get_name(self):
        """ """
        # Test product
        self.assertEqual(self.p1.get_name(), "Product 1")

        # Test variant. By default the name of a variant is inherited
        self.assertEqual(self.v1.get_name(), "Product 1")

        # Now we switch to active name.
        self.v1.active_name = True
        self.v1.save()

        # Now we get the description of the parent product
        self.assertEqual(self.v1.get_name(), "Variant 1")

    def test_get_option(self):
        """ """
        # Test variant 1
        option = self.v1.get_option(property_id=self.color.id)
        self.assertEqual(option, str(self.red.id))

        option = self.v1.get_option(property_id=self.size.id)
        self.assertEqual(option, str(self.m.id))

        # Test variant 2
        option = self.v2.get_option(property_id=self.color.id)
        self.assertEqual(option, str(self.green.id))

        option = self.v2.get_option(property_id=self.size.id)
        self.assertEqual(option, str(self.l.id))

        # Pass a roperty id that doesn't exists
        option = self.v1.get_option(property_id="dummy")
        self.assertEqual(option, None)

    def test_get_variant_properties(self):
        """ """
        self.color.type = PROPERTY_TEXT_FIELD
        self.color.save()

        self.size.type = PROPERTY_TEXT_FIELD
        self.size.save()

        options = [p["value"] for p in self.v1.get_variant_properties()]
        self.assertFalse(str(self.ppv_color_red.value) not in options)
        self.assertFalse(str(self.ppv_size_m.value) not in options)

        options = [p["value"] for p in self.v2.get_variant_properties()]
        self.assertFalse(str(self.ppv_color_green.value) not in options)
        self.assertFalse(str(self.ppv_size_l.value) not in options)

    def test_get_displayed_properties(self):
        """ """
        self.color.type = PROPERTY_TEXT_FIELD
        self.color.display_on_product = True
        self.color.save()

        self.size.type = PROPERTY_TEXT_FIELD
        self.size.display_on_product = True
        self.size.save()

        # First add some variant property values
        ppv_color_red = ProductPropertyValue.objects.create(
            product=self.p1, property=self.color, value=self.red.id, type=PROPERTY_VALUE_TYPE_DISPLAY
        )
        ppv_size_m = ProductPropertyValue.objects.create(
            product=self.p1, property=self.size, value=self.m.id, type=PROPERTY_VALUE_TYPE_DISPLAY
        )
        ppv_color_green = ProductPropertyValue.objects.create(
            product=self.p2, property=self.color, value=self.green.id, type=PROPERTY_VALUE_TYPE_DISPLAY
        )
        ppv_size_l = ProductPropertyValue.objects.create(
            product=self.p2, property=self.size, value=self.l.id, type=PROPERTY_VALUE_TYPE_DISPLAY
        )

        options = [p["value"] for p in self.p1.get_displayed_properties()]
        self.assertFalse(str(ppv_color_red.value) not in options)
        self.assertFalse(str(ppv_size_m.value) not in options)

        options = [p["value"] for p in self.p2.get_displayed_properties()]
        self.assertFalse(str(ppv_color_green.value) not in options)
        self.assertFalse(str(ppv_size_l.value) not in options)

    def test_has_option(self):
        """ """
        # Variant 1 has color/red and size/m
        result = self.v1.has_option(None, self.color, self.red)
        self.assertEqual(result, True)

        result = self.v1.has_option(None, self.size, self.m)
        self.assertEqual(result, True)

        result = self.v1.has_option(None, self.color, self.green)
        self.assertEqual(result, False)

        result = self.v1.has_option(None, self.size, self.l)
        self.assertEqual(result, False)

        # Variant 2 has color/green and size/l
        result = self.v2.has_option(None, self.color, self.green)
        self.assertEqual(result, True)

        result = self.v2.has_option(None, self.size, self.l)
        self.assertEqual(result, True)

        result = self.v2.has_option(None, self.color, self.red)
        self.assertEqual(result, False)

        result = self.v2.has_option(None, self.size, self.m)
        self.assertEqual(result, False)

    def test_get_price(self):
        """ """
        # Test product
        self.assertEqual(self.p1.get_price(self.request), 1.0)

        # Test variant. By default the price of a variant is inherited
        self.assertEqual(self.v1.get_price(self.request), 1.0)

        # Now we switch to active price.
        self.v1.active_price = True
        self.v1.save()

        # Now we get the price of the parent product
        self.assertEqual(self.v1.get_price(self.request), 2.0)

    def test_get_price_gross(self):
        """Tests the gross price of a product and a variant. Takes active_price
        of the variant into account.
        """
        # Test product
        self.assertEqual(self.p1.get_price_gross(self.request), 1.0)

        # Test variant. By default the price_gross of a variant is inherited
        self.assertEqual(self.v1.get_price_gross(self.request), 1.0)

        # Now we switch to active price.
        self.v1.active_price = True
        self.v1.save()

        # Now we get the price gross of the parent product
        self.assertEqual(self.v1.get_price_gross(self.request), 2.0)

    def test_get_price_net(self):
        """Tests the net price of a product and a variant. Takes active_price of
        the variant into account.
        """
        # Test product
        self.assertEqual("%.2f" % self.p1.get_price_net(self.request), "0.84")

        # Test variant. By default the price_net of a variant is inherited,
        # but the tax is.
        self.assertEqual("%.2f" % self.v1.get_price_net(self.request), "0.84")

        # Now we switch to ctive price.
        self.v1.active_price = True
        self.v1.save()

        # Now we get the price net of the parent product
        self.assertEqual("%.2f" % self.v1.get_price_net(self.request), "1.68")

    def test_get_standard_price_1(self):
        """Test the price vs. standard price for a product."""
        # By default get_standard_price returns then normal price of the product
        standard_price = self.p1.get_standard_price(self.request)
        self.assertEqual(standard_price, 1.0)

        # Switch to for sale
        self.p1.for_sale = True
        self.p1.save()

        # If the product is for sale ``get_price`` returns the for sale price
        price = self.p1.get_price(self.request)
        self.assertEqual(price, 0.5)

        # But ``get_standard_price`` returns still the normal price
        standard_price = self.p1.get_standard_price(self.request)
        self.assertEqual(standard_price, 1.0)

    def test_get_standard_price_2(self):
        """Test the price vs. standard price for a variant."""
        #
        self.p1.for_sale = False
        self.p1.save()

        self.v1.active_price = False
        self.v1.active_for_sale_price = False
        self.v1.save()

        self.assertEqual(self.v1.get_standard_price(self.request), 1.0)
        self.assertEqual(self.v1.get_price(self.request), 1.0)
        self.assertEqual(self.v1.get_for_sale(), False)

        #
        self.p1.for_sale = False
        self.p1.save()

        self.v1.active_price = False
        self.v1.active_for_sale_price = True
        self.v1.save()

        self.assertEqual(self.v1.get_standard_price(self.request), 1.0)
        self.assertEqual(self.v1.get_price(self.request), 1.0)
        self.assertEqual(self.v1.get_for_sale(), False)

        #
        self.p1.for_sale = False
        self.p1.save()

        self.v1.active_price = True
        self.v1.active_for_sale_price = False
        self.v1.save()

        self.assertEqual(self.v1.get_standard_price(self.request), 2.0)
        self.assertEqual(self.v1.get_price(self.request), 2.0)
        self.assertEqual(self.v1.get_for_sale(), False)

        #
        self.p1.for_sale = False
        self.p1.save()

        self.v1.active_price = True
        self.v1.active_for_sale_price = True
        self.v1.save()

        self.assertEqual(self.v1.get_standard_price(self.request), 2.0)
        self.assertEqual(self.v1.get_price(self.request), 2.0)
        self.assertEqual(self.v1.get_for_sale(), False)

        #
        self.p1.for_sale = True
        self.p1.save()

        self.v1.active_price = False
        self.v1.active_for_sale_price = False
        self.v1.save()

        self.assertEqual(self.v1.get_standard_price(self.request), 1.0)
        self.assertEqual(self.v1.get_price(self.request), 0.5)
        self.assertEqual(self.v1.get_for_sale(), True)

        #
        self.p1.for_sale = True
        self.p1.save()

        self.v1.active_price = False
        self.v1.active_for_sale_price = True
        self.v1.save()

        self.assertEqual(self.v1.get_standard_price(self.request), 1.0)
        self.assertEqual(self.v1.get_price(self.request), 1.5)
        self.assertEqual(self.v1.get_for_sale(), True)

        #
        self.p1.for_sale = True
        self.p1.save()

        self.v1.active_price = True
        self.v1.active_for_sale_price = False
        self.v1.save()

        self.assertEqual(self.v1.get_standard_price(self.request), 2.0)
        self.assertEqual(self.v1.get_price(self.request), 0.5)
        self.assertEqual(self.v1.get_for_sale(), True)

        #
        self.p1.for_sale = True
        self.p1.save()

        self.v1.active_price = True
        self.v1.active_for_sale_price = True
        self.v1.save()

        self.assertEqual(self.v1.get_standard_price(self.request), 2.0)
        self.assertEqual(self.v1.get_price(self.request), 1.5)
        self.assertEqual(self.v1.get_for_sale(), True)

        #
        self.p1.for_sale = True
        self.p1.save()

        self.v1.active_for_sale = CHOICES_STANDARD
        self.v1.save()

        self.assertEqual(self.v1.get_for_sale(), True)

        self.v1.active_for_sale = CHOICES_YES
        self.v1.save()

        self.assertEqual(self.v1.get_for_sale(), True)

        self.v1.active_for_sale = CHOICES_NO
        self.v1.save()

        self.assertEqual(self.v1.get_for_sale(), False)

        #
        self.p1.for_sale = False
        self.p1.save()

        self.v1.active_for_sale = CHOICES_STANDARD
        self.v1.save()

        self.assertEqual(self.v1.get_for_sale(), False)

        self.v1.active_for_sale = CHOICES_YES
        self.v1.save()

        self.assertEqual(self.v1.get_for_sale(), True)

        self.v1.active_for_sale = CHOICES_NO
        self.v1.save()

        self.assertEqual(self.v1.get_for_sale(), False)

    def test_get_base_price(self):
        """Tests the base price of a product."""
        self.request.user = AnonymousUser()
        self.assertEqual(self.p1.get_base_price(self.request), 0.0)
        self.assertEqual(self.p1.get_base_price_net(self.request), 0.0)
        self.assertEqual(self.p1.get_base_price_gross(self.request), 0.0)

        self.p1.base_price_amount = 0.5
        self.p1.save()

        self.assertEqual(self.p1.get_base_price(self.request), 2)
        self.assertEqual("%.2f" % self.p1.get_base_price_net(self.request), "1.68")
        self.assertEqual(self.p1.get_base_price_gross(self.request), 2)

        self.p1.price_calculator = "lfs.net_price.calculator.NetPriceCalculator"
        self.p1.save()

        self.assertEqual(self.p1.get_base_price(self.request), 2)
        self.assertEqual(self.p1.get_base_price_net(self.request), 2)
        self.assertEqual("%.2f" % self.p1.get_base_price_gross(self.request), "2.38")

    def test_get_base_price_for_variant(self):
        """Tests the base price of a product."""
        self.request.user = AnonymousUser()
        self.assertEqual(self.v1.get_base_price(self.request), 0.0)
        self.assertEqual(self.v1.get_base_price_net(self.request), 0.0)
        self.assertEqual(self.v1.get_base_price_gross(self.request), 0.0)

        self.p1.base_price_amount = 0.5
        self.p1.save()

        self.assertEqual(self.v1.get_base_price(self.request), 2)
        self.assertEqual("%.2f" % self.v1.get_base_price_net(self.request), "1.68")
        self.assertEqual(self.v1.get_base_price_gross(self.request), 2)

        self.v1.base_price_amount = 0.25
        self.v1.save()

        # base price for variant is not active, so the amount of the parent is taken.
        self.assertEqual(self.v1.get_base_price(self.request), 2)
        self.assertEqual("%.2f" % self.v1.get_base_price_net(self.request), "1.68")
        self.assertEqual(self.v1.get_base_price_gross(self.request), 2)

        self.v1.active_base_price = True
        self.v1.save()

        self.assertEqual(self.v1.get_base_price(self.request), 4)
        self.assertEqual("%.2f" % self.v1.get_base_price_net(self.request), "3.36")
        self.assertEqual(self.v1.get_base_price_gross(self.request), 4)

        self.p1.price_calculator = "lfs.net_price.calculator.NetPriceCalculator"
        self.p1.save()

        self.assertEqual(self.v1.get_base_price(self.request), 4)
        self.assertEqual(self.v1.get_base_price_net(self.request), 4)
        self.assertEqual("%.2f" % self.v1.get_base_price_gross(self.request), "4.76")

        self.v1.base_price_amount = 0
        self.v1.save()

        # Base price for variant is active but the value is 0
        self.assertEqual(self.v1.get_base_price(self.request), 0)
        self.assertEqual(self.v1.get_base_price_net(self.request), 0)
        self.assertEqual(self.v1.get_base_price_gross(self.request), 0)

    def test_get_sku(self):
        """ """
        # Test product
        self.assertEqual(self.p1.get_sku(), "SKU P1")

        # Test variant. By default the sku of a variant is *not* inherited
        self.assertEqual(self.v1.get_sku(), "SKU P1")

        # Now we switch to active sku.
        self.v1.active_sku = True
        self.v1.save()

        # Now we get the sku of the parent product
        self.assertEqual(self.v1.get_sku(), "SKU V1")

    def test_get_tax_rate(self):
        """ """
        tax_rate = self.p1.get_tax_rate(self.request)
        self.assertEqual(tax_rate, 19.0)

        # The variant has the same tax rate as the parent product
        tax_rate = self.v1.get_tax_rate(self.request)
        self.assertEqual(tax_rate, 19.0)

        # Product 2 doesn't have an assigned tax rate, hence it should be 0.0
        tax_rate = self.p2.get_tax_rate(self.request)
        self.assertEqual(tax_rate, 0.0)

    def test_get_tax(self):
        """ """
        tax = self.p1.get_tax(self.request)
        self.assertEqual("%.2f" % tax, "0.16")

        # The variant has the same tax rate as the parent product
        self.v1.active_price = False
        tax = self.v1.get_tax(self.request)
        self.assertEqual("%.2f" % tax, "0.16")

        # If the variant has an active price the tax has to take care of this.
        self.v1.active_price = True
        tax = self.v1.get_tax(self.request)
        self.assertEqual("%.2f" % tax, "0.32")

        # Product 2 doesn't have a assigned tax rate, hence the tax should 0.0
        tax = self.p2.get_tax(self.request)
        self.assertEqual("%.2f" % tax, "0.00")

    def test_get_related_products(self):
        """ """
        names = [p.name for p in self.p1.get_related_products()]
        self.assertEqual(names, ["Product 2", "Product 3"])

        names = [p.name for p in self.p2.get_related_products()]
        self.assertEqual(names, [])

        names = [p.name for p in self.p3.get_related_products()]
        self.assertEqual(names, [])

    def test_has_related_products(self):
        """ """
        result = self.p1.has_related_products()
        self.assertEqual(result, True)

        result = self.p2.has_related_products()
        self.assertEqual(result, False)

        result = self.p3.has_related_products()
        self.assertEqual(result, False)

    def test_has_variants(self):
        """ """
        result = self.p1.has_variants()
        self.assertEqual(result, True)

        result = self.p2.has_variants()
        self.assertEqual(result, False)

    def test_get_variants(self):
        """ """
        variants = self.p1.get_variants()

        self.assertEqual(len(variants), 2)
        self.assertFalse(self.v1 not in variants)
        self.assertFalse(self.v2 not in variants)

    def test_get_variant_has_variant(self):
        """Tests the order of passed options doesn't matter and the correct
        bevaviour if no variant exists for given options.
        """
        # Try the first variant (v1 - m, red)
        options = [
            "0|%s|%s" % (self.size.id, self.m.id),
            "0|%s|%s" % (self.color.id, self.red.id),
        ]

        result = self.p1.has_variant(options)
        self.assertTrue(result)

        variant = self.p1.get_variant(options)
        self.assertEqual(variant.id, self.v1.id)

        # The order of passed options doesn't matter.
        options = [
            "0|%s|%s" % (self.color.id, self.red.id),
            "0|%s|%s" % (self.size.id, self.m.id),
        ]

        result = self.p1.has_variant(options)
        self.assertTrue(result)

        variant = self.p1.get_variant(options)
        self.assertEqual(variant.id, self.v1.id)

        # Let's try the other variant (v2 - l, green)
        options = [
            "0|%s|%s" % (self.size.id, self.l.id),
            "0|%s|%s" % (self.color.id, self.green.id),
        ]

        result = self.p1.has_variant(options)
        self.assertTrue(result)

        variant = self.p1.get_variant(options)
        self.assertEqual(variant.id, self.v2.id)

        # The order of passed options doesn't matter.
        options = [
            "0|%s|%s" % (self.color.id, self.green.id),
            "0|%s|%s" % (self.size.id, self.l.id),
        ]

        result = self.p1.has_variant(options)
        self.assertTrue(result)

        variant = self.p1.get_variant(options)
        self.assertEqual(variant.id, self.v2.id)

        # Try to get a variant which doesn't exist
        options = [
            "0|%s|%s" % (self.color.id, self.green.id),
            "0|%s|%s" % (self.size.id, "xl"),
        ]

        result = self.p1.has_variant(options)
        self.assertFalse(result)

        variant = self.p1.get_variant(options)
        self.assertFalse(variant is not None)

    def test_get_default_variant(self):
        """Tests the default default_variant (which is the first one) and
        explicitly assigned variants
        """
        # If no default variant is set we get the first added variant
        default_variant = self.p1.get_default_variant()
        self.assertEqual(default_variant.id, self.v1.id)

        # Now we set the default variant to Variant 1
        self.p1.default_variant = self.v1
        default_variant = self.p1.get_default_variant()
        self.assertEqual(default_variant.id, self.v1.id)

        # Now we set the default variant to Variant 2
        self.p1.default_variant = self.v2
        self.p1.save()
        default_variant = self.p1.get_default_variant()
        self.assertEqual(default_variant.id, self.v2.id)

        # Now we set the default variant to Variant 2
        default_variant = self.p2.get_default_variant()
        self.assertEqual(default_variant, None)

    def test_sub_type(self):
        """Tests the sub type of products."""
        self.assertEqual(self.p1.is_standard(), False)
        self.assertEqual(self.p1.is_product_with_variants(), True)
        self.assertEqual(self.p1.is_variant(), False)

        self.assertEqual(self.p2.is_standard(), True)
        self.assertEqual(self.p2.is_product_with_variants(), False)
        self.assertEqual(self.p2.is_variant(), False)

        self.assertEqual(self.v1.is_standard(), False)
        self.assertEqual(self.v1.is_product_with_variants(), False)
        self.assertEqual(self.v1.is_variant(), True)

    def test_get_width(self):
        """Tests the width of product and variant."""
        # Test product
        self.assertEqual(self.p1.get_width(), 1.0)

        # Test variant. By default the width of a variant is inherited
        self.assertEqual(self.v1.get_width(), 1.0)

        # Now we switch to active dimensions.
        self.v1.active_dimensions = True
        self.v1.save()

        # Now we get the width of the variant itself
        self.assertEqual(self.v1.get_width(), 11.0)

    def test_get_height(self):
        """Tests the height of product and variant."""
        # Test product
        self.assertEqual(self.p1.get_height(), 2.0)

        # Test variant. By default the height of a variant is inherited
        self.assertEqual(self.v1.get_height(), 2.0)

        # Now we switch to active dimensions.
        self.v1.active_dimensions = True
        self.v1.save()

        # Now we get the height of the variant itself
        self.assertEqual(self.v1.get_height(), 12.0)

    def test_get_length(self):
        """Tests the length of product and variant."""
        # Test product
        self.assertEqual(self.p1.get_length(), 3.0)

        # Test variant. By default the length of a variant is inherited
        self.assertEqual(self.v1.get_length(), 3.0)

        # Now we switch to active dimensions.
        self.v1.active_dimensions = True
        self.v1.save()

        # Now we get the length of the variant itself
        self.assertEqual(self.v1.get_length(), 13.0)

    def test_get_weight(self):
        """Tests the weight of product and variant."""
        # Test product
        self.assertEqual(self.p1.get_weight(), 4.0)

        # Test variant. By default the weight of a variant is inherited
        self.assertEqual(self.v1.get_weight(), 4.0)

        # Now we switch to active dimensions.
        self.v1.active_dimensions = True
        self.v1.save()

        # Now we get the weight of the variant itself
        self.assertEqual(self.v1.get_weight(), 14.0)

    def setupAttachments(self):
        # Assign attachments to products
        self.attachment_P1_1_data = dict(title="Attachment P1-1", product=self.p1, position=10)
        self.attachment_P1_1 = ProductAttachment.objects.create(**self.attachment_P1_1_data)

        self.attachment_P1_2_data = dict(title="Attachment P1-2", product=self.p1, position=20)
        self.attachment_P1_2 = ProductAttachment.objects.create(**self.attachment_P1_2_data)

        self.attachment_V1_data = dict(
            title="Attachment V1",
            product=self.v1,
        )
        self.attachment_V1 = ProductAttachment.objects.create(**self.attachment_V1_data)

    def test_get_attachments(self):
        # retrieve attachments
        match_titles = [force_str(self.attachment_P1_1_data["title"]), force_str(self.attachment_P1_2_data["title"])]
        attachments = self.p1.get_attachments()
        attachments_titles = [force_str(x.title) for x in attachments]
        self.assertEqual(set(match_titles), set(attachments_titles))

        # check data
        first = attachments[0]
        for k, v in self.attachment_P1_1_data.items():
            self.assertEqual(force_str(getattr(first, k)), force_str(v))

        second = attachments[1]
        for k, v in self.attachment_P1_2_data.items():
            self.assertEqual(force_str(getattr(second, k)), force_str(v))

        # retrieve variant attachment
        attachments = self.v1.get_attachments()
        attachments_titles = [force_str(x.title) for x in attachments]
        match_titles = [force_str(self.attachment_V1_data["title"])]
        self.assertEqual(attachments_titles, match_titles)

        # delete variant attachment: we should get parent attachments
        self.attachment_V1.delete()
        pattachments = [x.title for x in self.p1.get_attachments()]
        vattachments = [x.title for x in self.v1.get_attachments()]
        self.assertEqual(pattachments, vattachments)

        # position
        self.attachment_P1_1.position = 20
        self.attachment_P1_1.save()
        self.attachment_P1_2.position = 10
        self.attachment_P1_2.save()
        attachments_titles = [x.title for x in self.p1.get_attachments()]
        match_titles = [self.attachment_P1_2_data["title"], self.attachment_P1_1_data["title"]]
        self.assertEqual(match_titles, attachments_titles)

    def test_get_type_of_quantity_field(self):
        result = self.p1.get_type_of_quantity_field()
        self.assertEqual(result, QUANTITY_FIELD_INTEGER)

        result = self.v1.get_type_of_quantity_field()
        self.assertEqual(result, QUANTITY_FIELD_INTEGER)

        self.p1.type_of_quantity_field = QUANTITY_FIELD_DECIMAL_1
        self.p1.save()

        result = self.p1.get_type_of_quantity_field()
        self.assertEqual(result, QUANTITY_FIELD_DECIMAL_1)
        result = self.v1.get_type_of_quantity_field()
        self.assertEqual(result, QUANTITY_FIELD_DECIMAL_1)

        self.p1.type_of_quantity_field = QUANTITY_FIELD_DECIMAL_2
        self.p1.save()

        result = self.p1.get_type_of_quantity_field()
        self.assertEqual(result, QUANTITY_FIELD_DECIMAL_2)
        result = self.v1.get_type_of_quantity_field()
        self.assertEqual(result, QUANTITY_FIELD_DECIMAL_2)

    def test_get_clean_quantity(self):
        result = self.p1.get_clean_quantity(1)
        self.assertEqual(result, 1)
        result = self.v1.get_clean_quantity(1)
        self.assertEqual(result, 1)

        result = self.p1.get_clean_quantity("1")
        self.assertEqual(result, 1)
        result = self.v1.get_clean_quantity("1")
        self.assertEqual(result, 1)

        result = self.p1.get_clean_quantity(1.0)
        self.assertEqual(result, 1)
        result = self.v1.get_clean_quantity(1.0)
        self.assertEqual(result, 1)

        result = self.p1.get_clean_quantity("1.0")
        self.assertEqual(result, 1)
        result = self.v1.get_clean_quantity("1.0")
        self.assertEqual(result, 1)

        result = self.p1.get_clean_quantity("A")
        self.assertEqual(result, 1)
        result = self.v1.get_clean_quantity("A")
        self.assertEqual(result, 1)

        self.p1.type_of_quantity_field = QUANTITY_FIELD_DECIMAL_1
        self.p1.save()

        result = self.p1.get_clean_quantity(1)
        self.assertEqual(result, "1.0")
        result = self.v1.get_clean_quantity(1)
        self.assertEqual(result, "1.0")

        result = self.p1.get_clean_quantity("1")
        self.assertEqual(result, "1.0")
        result = self.v1.get_clean_quantity("1")
        self.assertEqual(result, "1.0")

        result = self.p1.get_clean_quantity(1.0)
        self.assertEqual(result, "1.0")
        result = self.v1.get_clean_quantity(1.0)
        self.assertEqual(result, "1.0")

        result = self.p1.get_clean_quantity("1.0")
        self.assertEqual(result, "1.0")
        result = self.v1.get_clean_quantity("1.0")
        self.assertEqual(result, "1.0")

        result = self.p1.get_clean_quantity("A")
        self.assertEqual(result, "1.0")
        result = self.v1.get_clean_quantity("A")
        self.assertEqual(result, "1.0")

        self.p1.type_of_quantity_field = QUANTITY_FIELD_DECIMAL_2
        self.p1.save()

        result = self.p1.get_clean_quantity(1)
        self.assertEqual(result, "1.0")
        result = self.v1.get_clean_quantity(1)
        self.assertEqual(result, "1.0")

        result = self.p1.get_clean_quantity("1")
        self.assertEqual(result, "1.0")
        result = self.v1.get_clean_quantity("1")
        self.assertEqual(result, "1.0")

        result = self.p1.get_clean_quantity(1.0)
        self.assertEqual(result, "1.0")
        result = self.v1.get_clean_quantity(1.0)
        self.assertEqual(result, "1.0")

        result = self.p1.get_clean_quantity("1.0")
        self.assertEqual(result, "1.0")
        result = self.v1.get_clean_quantity("1.0")
        self.assertEqual(result, "1.0")

        result = self.p1.get_clean_quantity("A")
        self.assertEqual(result, "1.0")
        result = self.v1.get_clean_quantity("A")
        self.assertEqual(result, "1.0")


class ProductAccessoriesTestCase(TestCase):
    """Tests ProductAccessories (surprise, surprise)."""

    fixtures = ["lfs_shop.xml"]

    def setUp(self):
        """ """
        self.p1 = Product.objects.create(name="Product 1", slug="product-1", price=1.0, active=True)
        self.p2 = Product.objects.create(name="Product 2", slug="product-2", price=2.0, active=True)
        self.p3 = Product.objects.create(name="Product 3", slug="product-3", price=3.0, active=True)

        self.request = RequestFactory().get("/")
        self.request.session = SessionStore()

    def test_defaults(self):
        """Tests default values after creation."""
        pa = ProductAccessories.objects.create(product=self.p1, accessory=self.p2)
        self.assertEqual(pa.position, 999)
        self.assertEqual(pa.quantity, 1)

    def test_get_price(self):
        """Tests the calculation of the total price of a product accessory."""
        # Product 1 gets two accessories
        pa1 = ProductAccessories.objects.create(product=self.p1, accessory=self.p2, position=1, quantity=1)
        pa2 = ProductAccessories.objects.create(product=self.p1, accessory=self.p3, position=2, quantity=2)

        self.assertEqual(pa1.get_price(self.request), 2.0)
        self.assertEqual(pa2.get_price(self.request), 6.0)


class MiscTestCase(TestCase):
    """ """

    def test_get_unique_id_str(self):
        from lfs.catalog.models import get_unique_id_str

        id = get_unique_id_str()
        self.assertTrue(isinstance(id, str))
        self.assertEqual(len(id), len("dad27436-3468-4d27-97e4-5fd761db85da"))

    def test_delete_file(self):
        """
        Tests whether files on the file system are deleted properly when a File
        object has been deleted.
        """
        fh = open(os.path.join(os.path.dirname(__file__), "..", "utils", "data", "image1.jpg"), "rb")
        cf_1 = ContentFile(fh.read())

        file = File.objects.create(pk=1, title="Test File", slug="test-file", file=None)
        file.file.save("Laminat01.jpg", cf_1)

        self.assertTrue(os.path.exists(file.file.path))
        file.delete()
        self.assertFalse(os.path.exists(file.file.path))

    def test_delete_image(self):
        """
        Tests whether images on the file system are deleted properly when a
        Image object has been deleted.
        """
        fh = open(os.path.join(os.path.dirname(__file__), "..", "utils", "data", "image1.jpg"), "rb")
        cf_1 = ContentFile(fh.read())

        image = Image(title="Image 1")
        image.image.save("Laminat01.jpg", cf_1)
        image.save()

        path = image.image.path
        base, ext = os.path.splitext(path)
        for width, height in THUMBNAIL_SIZES:
            self.assertTrue(os.path.exists("%s.%sx%s%s" % (base, width, height, ext)))

        image.delete()

        for width, height in THUMBNAIL_SIZES:
            self.assertFalse(os.path.exists("%s.%sx%s%s" % (base, width, height, ext)))
