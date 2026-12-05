"""Fixtures that several test modules share."""

import pytest
from django.core.management import call_command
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
from lfs.manufacturer.models import Manufacturer
from lfs.marketing.models import Topseller
from lfs.page.models import Page
from lfs.portlet.models import FilterPortlet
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
    """A shop with a category, a subcategory, and a product that is also a topseller."""
    call_command("loaddata", "lfs_shop.xml", verbosity=0)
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
