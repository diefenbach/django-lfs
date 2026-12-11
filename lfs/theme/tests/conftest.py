"""Fixtures that several test modules share."""

import pytest
from django.conf import settings
from django.contrib.sites.models import Site
from django.core.management import call_command
from django.urls import reverse
from portlets.models import PortletAssignment, Slot

from lfs.catalog.models import (
    Category,
    GroupsPropertiesRelation,
    Image,
    Product,
    ProductPropertyValue,
    Property,
    PropertyGroup,
    PropertyOption,
)
from lfs.catalog.settings import PROPERTY_SELECT_FIELD, PROPERTY_VALUE_TYPE_FILTER
from lfs.checkout.settings import CHECKOUT_TYPE_ANON
from lfs.core.models import Shop
from lfs.customer.models import Customer
from lfs.manufacturer.models import Manufacturer
from lfs.marketing.models import Topseller
from lfs.page.models import Page
from lfs.payment.models import PaymentMethod
from lfs.portlet.models import FilterPortlet
from lfs.shipping.models import ShippingMethod
from lfs.theme.tests.test_product_images import png


@pytest.fixture
def fences(db):
    """Three fences: two red ones by Acme, a blue one by Zeta. The filter portlet shows property and manufacturer
    filters."""
    call_command("loaddata", "lfs_shop.xml", verbosity=0)
    acme = Manufacturer.objects.create(name="Acme", slug="acme")
    zeta = Manufacturer.objects.create(name="Zeta", slug="zeta")
    category = Category.objects.create(name="Fences", slug="fences")
    group = PropertyGroup.objects.create(name="Fences")
    colour = Property.objects.create(name="Colour", title="Colour", type=PROPERTY_SELECT_FIELD, filterable=True)
    GroupsPropertiesRelation.objects.create(group=group, property=colour)
    red = PropertyOption.objects.create(property=colour, name="Red", position=1)
    blue = PropertyOption.objects.create(property=colour, name="Blue", position=2)
    for slug, option, maker in (("a", red, acme), ("b", red, acme), ("c", blue, zeta)):
        product = Product.objects.create(name=slug, slug=slug, active=True, price=10, manufacturer=maker)
        category.products.add(product)
        group.products.add(product)
        ProductPropertyValue.objects.create(
            product=product,
            property=colour,
            property_group=group,
            value=str(option.pk),
            type=PROPERTY_VALUE_TYPE_FILTER,
        )
    PortletAssignment.objects.create(
        slot=Slot.objects.get_or_create(name="Right")[0],
        content=category,
        portlet=FilterPortlet.objects.create(show_manufacturer_filters=True),
    )


@pytest.fixture
def shop(db):
    """A shop with a category, a subcategory, and a product that is also a topseller.

    Three product cols, so the grid's upper limit shows; the model's default of 1 sets no limit.
    """
    call_command("loaddata", "lfs_shop.xml", verbosity=0)
    Shop.objects.update(product_cols=3)
    fences = Category.objects.create(name="Fences", slug="fences", template=1)  # with subcategories
    Category.objects.create(name="Wooden fences", slug="wooden-fences", parent=fences)
    product = Product.objects.create(name="Fence board", slug="fence-board", active=True, price=10)
    Category.objects.create(name="Boards", slug="boards").products.add(product)
    Topseller.objects.create(product=product, position=1)


@pytest.fixture
def categories(db, settings, tmp_path):
    """A category with an image and a product, and a subcategory-free one without an image."""
    settings.MEDIA_ROOT = tmp_path
    call_command("loaddata", "lfs_shop.xml", verbosity=0)
    terraces = Category.objects.create(name="Terraces", slug="terraces", meta_title="Wooden terraces")
    terraces.image.save("terraces.png", png(1200, 800))
    product = Product.objects.create(name="Decking board", slug="decking-board", active=True, price=10)
    Image(content=product, title="Decking.jpg", position=0).image.save("decking.png", png(800, 600))
    terraces.products.add(product)
    Category.objects.create(name="Fences", slug="fences")
    return terraces


@pytest.fixture
def manufacturer(db):
    """A manufacturer with two active products."""
    call_command("loaddata", "lfs_shop.xml", verbosity=0)
    auma = Manufacturer.objects.create(name="auma", slug="auma")
    for slug in ("a", "b"):
        Product.objects.create(name=slug, slug=slug, active=True, price=1, manufacturer=auma)
    return auma


@pytest.fixture
def page(db):
    """An active terms page whose meta title uses the page title."""
    call_command("loaddata", "lfs_shop.xml", verbosity=0)
    if not Page.objects.filter(pk=1).exists():
        Page.objects.create(pk=1, title="Root", slug="root")  # LFS serves no page with id 1
    return Page.objects.create(title="Terms", slug="terms", active=True, meta_title="<title>")


@pytest.fixture
def checkout_client(client, transactional_db):
    """A visitor with a deck board in the cart and an address who chose shipping and payment and sent that step."""
    call_command("loaddata", "lfs_shop.xml", verbosity=0)
    Site.objects.update_or_create(id=settings.SITE_ID, defaults={"domain": "shop.example", "name": "shop"})
    Shop.objects.update(checkout_type=CHECKOUT_TYPE_ANON)
    shipping = ShippingMethod.objects.create(name="Spedition", active=True, priority=1)
    payment, _ = PaymentMethod.objects.get_or_create(name="Vorkasse", defaults={"active": True, "priority": 1})
    board = Product.objects.create(name="Terrassendiele", slug="terrassendiele", price=10, active=True)
    client.post(reverse("lfs_add_to_cart"), {"action": "add-to-cart", "product_id": board.id, "quantity": 2})
    # Check and pay sends a visitor without a complete address back to the addresses step.
    address = {"firstname": "Bob", "lastname": "Builder", "line1": "Main Street 1", "city": "Hamburg", "code": "20095"}
    address.update({"country": "DE", "email": "bob@example.com", "phone": "040 1234"})
    client.post(reverse("lfs_checkout_addresses"), {f"invoice-{key}": value for key, value in address.items()})
    Customer.objects.update(selected_shipping_method=shipping, selected_payment_method=payment)
    client.post(reverse("lfs_checkout_payment_and_shipping"))
    return client
