"""Side columns: a column stands on the page only when one of its portlets shows something."""

import pytest
from django.core.management import call_command
from django.urls import reverse
from portlets.models import PortletAssignment, Slot

from lfs.catalog.models import Category, Product
from lfs.portlet.models import FilterPortlet


@pytest.fixture
def fences(db):
    """A category with a filter portlet on the right and one product, which inherits the portlet."""
    call_command("loaddata", "lfs_shop.xml", verbosity=0)
    category = Category.objects.create(name="Fences", slug="fences")
    category.products.add(Product.objects.create(name="Fence", slug="fence", active=True, price=10))
    PortletAssignment.objects.create(
        slot=Slot.objects.get_or_create(name="Right")[0], content=category, portlet=FilterPortlet.objects.create()
    )


def test_a_product_page_has_no_column_for_an_inherited_filter_portlet(client, fences):
    """The filter portlet shows nothing on a product; its empty column took a quarter of the page's width."""
    html = client.get(reverse("lfs_product", kwargs={"slug": "fence"})).content.decode()

    assert "<aside" not in html


def test_a_category_page_keeps_the_column_of_its_filter_portlet(client, fences):
    html = client.get(reverse("lfs_category", kwargs={"slug": "fences"})).content.decode()

    assert html.count("<aside") == 1
    assert 'id="portlet-filter"' in html
