"""Pagination of the list of manufacturers: icon buttons for paging and the count on the right. Product lists load
page by page instead (test_product_list.py)."""

import re

import pytest
from django.core.management import call_command
from django.urls import reverse

from lfs.manufacturer.models import Manufacturer


@pytest.fixture
def makers(db):
    """More manufacturers than fit on one page (25): two pages."""
    call_command("loaddata", "lfs_shop.xml", verbosity=0)
    for i in range(30):
        Manufacturer.objects.create(name=f"Maker {i}", slug=f"maker-{i}")


def pagination(client, query=""):
    """Return the HTML of the pagination bar of the list of manufacturers."""
    html = client.get(reverse("lfs_manufacturers") + query).content.decode()
    match = re.search(r'<nav class="lfs-pagination.*?</nav>', html, re.S)
    assert match, "no pagination bar on the page"
    return match.group(0)


def test_product_count_stands_on_its_own_without_parentheses(client, makers):
    bar = pagination(client)
    assert re.search(r'<span class="total-text[^"]*">\s*30 manufacturers\s*</span>', bar)
    assert "(30 manufacturers)" not in bar


def test_first_page_cannot_go_back(client, makers):
    bar = pagination(client)
    assert re.search(r'<span class="page-link[^"]*" aria-disabled="true">\s*<svg class="icon icon-chevrons-left"', bar)
    assert re.search(r'<span class="page-link[^"]*" aria-disabled="true">\s*<svg class="icon icon-chevron-left"', bar)
    assert re.search(r'<a class="page-link" href="[^"]*start=2[^"]*" aria-label="Next page">', bar)


def test_last_page_cannot_go_forward(client, makers):
    bar = pagination(client, "?start=2")
    assert re.search(r'<span class="page-link[^"]*" aria-disabled="true">\s*<svg class="icon icon-chevron-right"', bar)
    assert re.search(r'<span class="page-link[^"]*" aria-disabled="true">\s*<svg class="icon icon-chevrons-right"', bar)
    assert re.search(r'<a class="page-link" href="[^"]*start=1[^"]*" aria-label="First page">', bar)


def test_current_page_is_marked(client, makers):
    bar = pagination(client, "?start=2")
    assert re.search(r'<li class="page-item active" aria-current="page">\s*<span class="page-link">2</span>', bar)


@pytest.fixture
def manufacturers(db):
    """More manufacturers than fit on three pages of 25."""
    call_command("loaddata", "lfs_shop.xml", verbosity=0)
    Manufacturer.objects.bulk_create(Manufacturer(name=f"Maker {i:02}", slug=f"maker-{i:02}") for i in range(60))


def test_pagination_links_only_to_real_pages(client, manufacturers):
    """LFS leaves out the first/last page (None) when the page range shows it already."""
    starts = set(re.findall(r'href="/manufacturers/\?start=([^"&]*)', pagination(client)))
    assert starts == {"2", "3"}
