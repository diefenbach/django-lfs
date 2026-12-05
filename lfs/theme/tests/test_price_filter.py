"""Price filter in the filter portlet: a slider over the category's price range and two fields for exact amounts."""

import re

import pytest
from django.core.management import call_command
from django.urls import reverse
from portlets.models import PortletAssignment, Slot

from lfs.catalog.models import Category, Product
from lfs.portlet.models import FilterPortlet


@pytest.fixture
def fences(db):
    """A category with products from 2.50 to 49.90 and the filter portlet on its right."""
    call_command("loaddata", "lfs_shop.xml", verbosity=0)
    category = Category.objects.create(name="Fences", slug="fences")
    for slug, price in (("cheap", "2.50"), ("middle", "12"), ("dear", "49.90")):
        category.products.add(Product.objects.create(name=slug, slug=slug, active=True, price=price))
    PortletAssignment.objects.create(
        slot=Slot.objects.get_or_create(name="Right")[0], content=category, portlet=FilterPortlet.objects.create()
    )
    return category


def price_filter(client) -> str:
    """Return the price form of the filter portlet on the category page."""
    html = client.get(reverse("lfs_category", kwargs={"slug": "fences"})).content.decode()
    return re.search(r'<form action="/set-price-filter/fences/".*?</form>', html, re.S).group(0)


def slider(form: str) -> dict[str, str]:
    """Return the range of the slider and the values of its two handles."""
    return {
        "lower": re.search(r'data-lower="([^"]*)"', form).group(1),
        "upper": re.search(r'data-upper="([^"]*)"', form).group(1),
        "min": re.search(r'class="price-slider-min"[^>]*value="([^"]*)"', form, re.S).group(1),
        "max": re.search(r'class="price-slider-max"[^>]*value="([^"]*)"', form, re.S).group(1),
    }


def test_slider_spans_the_prices_of_the_category(client, fences):
    assert slider(price_filter(client)) == {"lower": "2.5", "upper": "49.9", "min": "2.5", "max": "49.9"}


def test_slider_keeps_the_full_range_while_a_price_filter_is_set(client, fences):
    """Otherwise the slider would shrink to the chosen range and could not be widened again."""
    price_filter(client)  # filters are set on the category page; entering another category resets them
    client.post(reverse("lfs_set_price_filter", args=["fences"]), {"min": "5", "max": "20"})

    assert slider(price_filter(client)) == {"lower": "2.5", "upper": "49.9", "min": "5.0", "max": "20.0"}


def test_no_slider_when_all_products_cost_the_same(client, fences):
    Product.objects.exclude(slug="middle").update(active=False)

    form = price_filter(client)

    assert "price-slider" not in form
    assert 'name="min"' in form and 'name="max"' in form


def test_filter_portlet_brings_no_script_of_its_own(client, fences):
    """htmx swaps the portlet in after every filtering; a script in it would add its handlers again each time."""
    html = client.get(reverse("lfs_category", kwargs={"slug": "fences"})).content.decode()
    start = html.index('id="portlet-filter"')

    assert "<script" not in html[start : html.index("Reset all filters", start) + 200]


def test_fields_for_exact_amounts_are_labelled_and_show_the_currency(client, fences):
    form = price_filter(client)

    for name, label in (("min", "Minimum price"), ("max", "Maximum price")):
        field = re.search(rf'<input[^>]*name="{name}"[^>]*>', form, re.S).group(0)
        assert f'aria-label="{label}"' in field
        assert 'inputmode="decimal"' in field
    assert form.count('<span class="input-group-text">EUR</span>') == 2


def test_price_filter_takes_the_full_width_of_the_portlet(client, fences):
    """In half the width on phones its two fields were so narrow that they showed only the first digit."""
    html = client.get(reverse("lfs_category", kwargs={"slug": "fences"})).content.decode()
    item = re.search(
        r'<div class="([^"]*portlet-item[^"]*)">\s*<div class="filter-title">\s*<span>\s*Price', html
    ).group(1)

    assert {c for c in item.split() if c.startswith("col")} == {"col-12"}
