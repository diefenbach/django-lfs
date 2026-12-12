"""Top sellers: the portlet links to the shop's top seller page (LFS 1.12), which shows them in the shop's frame."""

import re

import pytest
from django.core.management import call_command
from django.urls import reverse
from django.utils import translation
from portlets.models import PortletAssignment, Slot

from lfs.catalog.models import Category, Product
from lfs.marketing.models import Topseller
from lfs.portlet.models import TopsellerPortlet


@pytest.fixture
def topseller(db):
    """A fence chosen as top seller, in a category with the top seller portlet."""
    call_command("loaddata", "lfs_shop.xml", verbosity=0)
    category = Category.objects.create(name="Fences", slug="fences")
    fence = Product.objects.create(name="Lärchenzaun", slug="laerchenzaun", active=True, price=99)
    category.products.add(fence)
    Topseller.objects.create(product=fence, position=1)
    PortletAssignment.objects.create(
        slot=Slot.objects.get_or_create(name="Right")[0], content=category, portlet=TopsellerPortlet.objects.create()
    )
    return fence


def test_portlet_links_to_the_top_seller_page(client, topseller):
    html = client.get(reverse("lfs_category", kwargs={"slug": "fences"})).content.decode()

    portlet = re.search(
        r'<div class="topseller-portlet portlet">.*?<div class="portlet-footer">(.*?)</div>', html, re.S
    )
    assert portlet, "no top seller portlet on the page"
    assert re.search(r'<a href="/topseller/">\s*All topseller', portlet.group(1))


def test_top_seller_page_shows_them_as_product_cards_in_the_shop_frame(client, topseller):
    response = client.get(reverse("lfs_topseller"))

    assert response.status_code == 200
    html = response.content.decode()
    link = reverse("lfs_product", kwargs={"slug": "laerchenzaun"})
    assert f'<a class="stretched-link" href="{link}">Lärchenzaun</a>' in html


def test_top_seller_page_without_top_sellers_says_so_in_german(client, db):
    call_command("loaddata", "lfs_shop.xml", verbosity=0)
    with translation.override("de"):
        html = client.get(reverse("lfs_topseller"), HTTP_ACCEPT_LANGUAGE="de").content.decode()

    assert "Es gibt noch keine Topseller." in html
