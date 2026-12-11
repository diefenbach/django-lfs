"""Pages that show nothing (search without hits, empty cart, unknown address) offer ways on instead of a dead end."""

import re

import pytest
from django.core.management import call_command
from django.urls import reverse
from django.utils import translation

from lfs.catalog.models import Category


@pytest.fixture
def shop(db):
    """A shop with two top-level categories, one with a child."""
    call_command("loaddata", "lfs_shop.xml", verbosity=0)
    fences = Category.objects.create(name="Holzzäune", slug="holzzaeune", position=10)
    Category.objects.create(name="Hochbeete", slug="hochbeete", position=20)
    Category.objects.create(name="Jägerzaun", slug="jaegerzaun", parent=fences)


def _next_steps(html: str) -> str:
    """Return the text of the help block, failing when the page has none."""
    match = re.search(r'<div class="next-steps".*?<!-- /next-steps -->', html, re.S)
    assert match, "no help block"
    return match.group(0)


def _get(client, url: str) -> str:
    with translation.override("de"):
        return client.get(url, HTTP_ACCEPT_LANGUAGE="de").content.decode()


def test_search_without_hits_gives_tips_and_ways_on(client, shop):
    block = _next_steps(_get(client, reverse("lfs_search") + "?q=xyzqqq"))

    assert "Schreibweise" in block
    assert 'href="/"' in block
    assert f'href="{reverse("lfs_contact_form")}"' in block


def test_empty_cart_leads_back_to_the_shop(client, shop):
    block = _next_steps(_get(client, reverse("lfs_cart")))

    assert 'href="/"' in block
    assert f'href="{reverse("lfs_contact_form")}"' in block
    assert "Schreibweise" not in block  # search tips only where a search found nothing


def test_unknown_address_leads_back_to_the_shop(client, shop):
    response = client.get("/gibt-es-nicht/", HTTP_ACCEPT_LANGUAGE="de")

    assert response.status_code == 404
    block = _next_steps(response.content.decode())
    assert 'href="/"' in block
    assert f'href="{reverse("lfs_contact_form")}"' in block


def test_search_with_hits_has_no_help_block(client, shop):
    from lfs.catalog.models import Product

    Product.objects.create(name="Zaunlatte", slug="zaunlatte", active=True, price=2)

    html = _get(client, reverse("lfs_search") + "?q=Zaunlatte")

    assert 'class="next-steps"' not in html


@pytest.mark.parametrize("url", ["/search/?q=xyzqqq", "/cart/", "/gibt-es-nicht/"])
def test_pages_without_content_offer_the_main_categories(client, shop, url):
    """Tiles of the top-level categories, so the visitor can go on browsing; no subcategories."""
    block = _next_steps(client.get(url, HTTP_ACCEPT_LANGUAGE="de").content.decode())

    assert re.findall(r'class="category-tile"[^>]*href="([^"]+)"', block) == [
        "/category-holzzaeune/",
        "/category-hochbeete/",
    ]
    assert "Jägerzaun" not in block
