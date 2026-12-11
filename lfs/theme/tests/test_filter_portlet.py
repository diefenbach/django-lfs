"""Filter portlet: the number of products of each filter option stands in its own element, not in parentheses."""

import re

from django.urls import reverse
from django.utils import translation

from lfs.catalog.models import (
    Property,
    PropertyGroup,
    PropertyOption,
)
from lfs.manufacturer.models import Manufacturer


def portlet(client) -> str:
    """Return the filter portlet of the category page, without its footer."""
    html = client.get(reverse("lfs_category", kwargs={"slug": "fences"})).content.decode()
    start = html.index('id="portlet-filter"')
    return html[start : html.index("</aside>", start)]  # the footer shows only while a filter is set


def test_product_counts_stand_in_their_own_element_without_parentheses(client, fences):
    """In parentheses the counts ran along with the names; in an element of their own they line up on the right."""
    html = portlet(client)

    assert not re.search(r"\(\s*\d+\s*\)", html)
    assert re.findall(r'<span class="filter-count">(\d+)</span>', html) == ["2", "1", "2", "1"]  # red, blue, Acme, Zeta


def test_filters_stand_in_one_column_on_phones(client, fences):
    """In two columns on a 320 px phone the names wrapped and the counts ran into the next column."""
    items = re.findall(r'<div class="([^"]*portlet-item[^"]*)"', portlet(client))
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
    assert "Colour" in html[html.index('id="filter-body"') :]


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
    client.get(reverse("lfs_category", kwargs={"slug": "fences"}))  # entering a category resets its filters
    client.get(reverse("lfs_set_product_filter", args=["fences", PropertyGroup.objects.get().pk, colour.pk, red.pk]))
    client.post(reverse("lfs_set_price_filter", args=["fences"]), {"min": "1", "max": "100"})
    html = client.get(reverse("lfs_category", kwargs={"slug": "fences"})).content.decode()
    start = html.index('id="portlet-filter"')
    tags = re.findall(r'<[a-z]+\b[^>]*hx-target="\.cpd"[^>]*>', html[start:])

    assert len(tags) >= 4  # price filter (reset and form), a property option, the property reset, reset all
    assert all(re.search(r'hx-swap="outerHTML\b', tag) for tag in tags), tags


def category_page(client) -> str:
    """Return the category page of the fences."""
    return client.get(reverse("lfs_category", kwargs={"slug": "fences"})).content.decode()


def test_reset_all_filters_shows_only_while_a_filter_is_set(client, fences):
    """Without a filter the link reset nothing, yet looked like there was something to reset."""
    reset = reverse("lfs_reset_all_product_filter", args=["fences"])
    assert reset not in category_page(client)

    client.get(reverse("lfs_set_manufacturer_filter", args=["fences", Manufacturer.objects.get(name="Acme").pk]))

    assert reset in category_page(client)


def test_open_filter_ends_with_a_button_to_the_products(client, fences):
    """Below xl the open filter covered the list, and nothing told how many products were left: the button names
    them (portlets.js puts the list's number into data-label) and goes to the list. From xl it is not needed."""
    with translation.override("de"):
        html = category_page(client)
    body = html[html.index('id="filter-body"') :]
    [block] = re.findall(r'<div class="filter-show-products ([^"]*)">\s*<button[^>]*data-label="([^"]*)"', body)
    [total] = re.findall(r'<div class="row cpd" data-total-text="([^"]*)"', html)

    assert block == ("d-xl-none", "{total} anzeigen")
    assert total == "3 Produkte"


def test_filter_options_carry_what_the_script_sorts_and_folds_by(client, fences):
    """portlets.js sorts numbers by value and folds the options after the fifth: it needs each option's name, a key
    per filter that stays the same across the filter requests, and the label of its button in German."""
    with translation.override("de"):
        html = portlet(client)

    assert re.findall(r'class="filter-option" data-name="([^"]*)"', html) == ["Red", "Blue"]
    [key] = re.findall(r'data-filter-options="([^"]*)"', html)
    group, colour = PropertyGroup.objects.get(), Property.objects.get(name="Colour")
    assert key == f"{group.pk}-{colour.pk}"
    assert 'data-more-label="+ {n} weitere"' in html
