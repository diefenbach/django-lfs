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


def test_filters_fold_behind_a_button_below_xl_and_stay_open_from_xl(client, fences):
    """Below xl the portlet stands above the category's heading; open, it pushed heading and products far down."""
    html = portlet(client)
    button = re.search(r"<button\b[^>]*>", html).group(0)
    body = re.search(r'<div\b[^>]*id="filter-body"[^>]*>', html).group(0)

    assert 'data-bs-toggle="collapse"' in button and 'data-bs-target="#filter-body"' in button
    assert "d-xl-none" in button.split('class="')[1].split('"')[0]
    assert {"collapse", "d-xl-block"} <= set(body.split('class="')[1].split('"')[0].split())
    assert "show" not in body
    assert "Colour" in html[html.index('id="filter-body"'):]


def toggle(client) -> str:
    """Return the button that folds the filters open."""
    html = portlet(client)
    return html[html.index("<button") : html.index("</button>")]


def test_button_shows_how_many_filters_are_set(client, fences):
    """Folded, the filters cannot be seen; the number tells that the products shown are filtered."""
    assert "filter-active-count" not in toggle(client)

    colour = Property.objects.get(name="Colour")
    red = PropertyOption.objects.get(name="Red")
    client.get(reverse("lfs_set_product_filter", args=["fences", PropertyGroup.objects.get().pk, colour.pk, red.pk]))
    client.get(reverse("lfs_set_manufacturer_filter", args=["fences", Manufacturer.objects.get(name="Acme").pk]))
    client.post(reverse("lfs_set_price_filter", args=["fences"]), {"min": "1", "max": "100"})

    assert re.search(r'class="[^"]*filter-active-count[^"]*">\s*3\b', toggle(client))


def test_filters_replace_the_product_list_instead_of_nesting_a_new_one_in_it(client, fences):
    """With innerHTML the fetched `.cpd` row landed inside the old one: two nested rows, a narrower grid."""
    colour = Property.objects.get(name="Colour")
    red = PropertyOption.objects.get(name="Red")
    client.get(reverse("lfs_set_product_filter", args=["fences", PropertyGroup.objects.get().pk, colour.pk, red.pk]))
    client.post(reverse("lfs_set_price_filter", args=["fences"]), {"min": "1", "max": "100"})
    html = client.get(reverse("lfs_category", kwargs={"slug": "fences"})).content.decode()
    start = html.index('id="portlet-filter"')
    tags = re.findall(r'<[a-z]+\b[^>]*hx-target="\.cpd"[^>]*>', html[start:])

    assert len(tags) >= 4  # price filter (reset and form), a property option, the property reset, reset all
    assert all(re.search(r'hx-swap="outerHTML\b', tag) for tag in tags), tags
