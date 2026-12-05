"""Pagination of product lists: icon buttons for paging and the product count on the right."""

import re

import pytest
from django.core.management import call_command
from django.urls import reverse

from lfs.catalog.models import Category, Product


@pytest.fixture
def category(db):
    """A category with more products than fit on one page."""
    call_command("loaddata", "lfs_shop.xml", verbosity=0)
    category = Category.objects.create(name="Fences", slug="fences")
    for i in range(30):
        product = Product.objects.create(name=f"Fence {i}", slug=f"fence-{i}", active=True, price=10)
        category.products.add(product)
    return category


def pagination(client, query=""):
    """Return the HTML of the pagination bar of the category page."""
    html = client.get(reverse("lfs_category", kwargs={"slug": "fences"}) + query).content.decode()
    match = re.search(r'<nav class="lfs-pagination.*?</nav>', html, re.S)
    assert match, "no pagination bar on the page"
    return match.group(0)


def test_product_count_stands_on_its_own_without_parentheses(client, category):
    bar = pagination(client)
    assert re.search(r'<span class="total-text[^"]*">\s*30 products\s*</span>', bar)
    assert "(30 products)" not in bar


def test_first_page_cannot_go_back(client, category):
    bar = pagination(client)
    assert re.search(r'<span class="page-link[^"]*" aria-disabled="true">\s*<i class="bi bi-chevron-double-left"', bar)
    assert re.search(r'<span class="page-link[^"]*" aria-disabled="true">\s*<i class="bi bi-chevron-left"', bar)
    assert re.search(r'<a class="page-link" href="[^"]*start=2[^"]*" aria-label="Next page">', bar)


def test_last_page_cannot_go_forward(client, category):
    bar = pagination(client, "?start=4")
    assert re.search(r'<span class="page-link[^"]*" aria-disabled="true">\s*<i class="bi bi-chevron-right"', bar)
    assert re.search(r'<span class="page-link[^"]*" aria-disabled="true">\s*<i class="bi bi-chevron-double-right"', bar)
    assert re.search(r'<a class="page-link" href="[^"]*start=1[^"]*" aria-label="First page">', bar)


def test_current_page_is_marked(client, category):
    bar = pagination(client, "?start=2")
    assert re.search(r'<li class="page-item active" aria-current="page">\s*<span class="page-link">2</span>', bar)


def test_category_pages_swap_only_the_product_list(client, category):
    """Paging must not reload the whole page (the static block above the list would flash)."""
    nav = re.match(r"<nav [^>]*>", pagination(client)).group(0)
    assert 'hx-boost="true"' in nav
    assert 'hx-target=".cpd"' in nav
    assert 'hx-select=".cpd"' in nav
    assert 'hx-swap="outerHTML' in nav


def test_only_the_bottom_bar_scrolls_to_the_start_of_the_list(client, category):
    """The top bar is next to the start of the list already; scrolling there would hide the block above it."""
    html = client.get(reverse("lfs_category", kwargs={"slug": "fences"})).content.decode()
    top, bottom = re.findall(r'<nav class="lfs-pagination[^>]*>', html)
    assert 'hx-swap="outerHTML show:none"' in top
    assert 'hx-swap="outerHTML show:.cpd:top"' in bottom


def test_search_pages_keep_plain_links(client, category):
    """The search results have no product list container to swap, so htmx would break paging there."""
    html = client.get(reverse("lfs_search") + "?q=Fence").content.decode()
    bar = re.search(r'<nav class="lfs-pagination.*?</nav>', html, re.S).group(0)
    assert "start=2" in bar
    assert "hx-boost" not in bar
