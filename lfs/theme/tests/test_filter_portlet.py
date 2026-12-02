"""Filter portlet: the number of products of each filter option stands in its own element, not in parentheses."""

import re

import pytest
from django.core.management import call_command
from django.urls import reverse
from portlets.models import PortletAssignment, Slot

from lfs.catalog.models import (
    Category,
    GroupsPropertiesRelation,
    Product,
    ProductPropertyValue,
    Property,
    PropertyGroup,
    PropertyOption,
)
from lfs.catalog.settings import PROPERTY_SELECT_FIELD, PROPERTY_VALUE_TYPE_FILTER
from lfs.manufacturer.models import Manufacturer
from lfs.portlet.models import FilterPortlet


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
            product=product, property=colour, property_group=group, value=str(option.pk), type=PROPERTY_VALUE_TYPE_FILTER
        )
    PortletAssignment.objects.create(
        slot=Slot.objects.get_or_create(name="Right")[0],
        content=category,
        portlet=FilterPortlet.objects.create(show_manufacturer_filters=True),
    )


def portlet(client) -> str:
    """Return the filter portlet of the category page, without its footer."""
    html = client.get(reverse("lfs_category", kwargs={"slug": "fences"})).content.decode()
    start = html.index('id="portlet-filter"')
    return html[start : html.index('class="portlet-footer"', start)]


def test_product_counts_stand_in_their_own_element_without_parentheses(client, fences):
    """In parentheses the counts ran along with the names; in an element of their own they line up on the right."""
    html = portlet(client)

    assert not re.search(r"\(\s*\d+\s*\)", html)
    assert re.findall(r'<span class="filter-count">(\d+)</span>', html) == ["2", "1", "2", "1"]  # red, blue, Acme, Zeta


def test_filters_stand_in_one_column_on_phones(client, fences):
    """In two columns on a 320 px phone the names wrapped and the counts ran into the next column."""
    items = re.findall(r'<div class="([^"]*portlet-item[^"]*)">', portlet(client))
    filters = [set(c.split()) for c in items if "price-filter" not in c]

    assert len(filters) == 2  # colour, manufacturer
    assert all({"col-12", "col-sm-6", "col-xl-12"} <= f and "col-6" not in f for f in filters)
