"""Category heading and description stand above the columns, so on phones they come before the filter portlet."""

import re

from django.urls import reverse

from lfs_theme.tests.test_filter_portlet import fences  # noqa: F401 (fixture)
from lfs_theme.tests.test_product_cards import shop  # noqa: F401 (fixture)
from lfs.catalog.models import Category


def page(client, slug: str) -> str:
    """Return the category page's HTML."""
    response = client.get(reverse("lfs_category", kwargs={"slug": slug}))
    assert response.status_code == 200
    return response.content.decode()


def columns(html: str) -> int:
    """Return where the row of portlet slots and content column starts.

    Below xl CSS puts the slots (with the filter portlet) above the content column, whatever comes first in the HTML;
    only what stands before this row comes before the filter on phones.
    """
    return html.index('<div class="row">', html.index('id="content"'))


def test_heading_and_description_stand_above_the_filter_and_the_products(client, fences):
    """Inside the content column the heading came after the filter portlet on phones."""
    Category.objects.filter(slug="fences").update(description="<p>Wooden fences.</p>")
    html = page(client, "fences")

    assert re.findall(r"<h1\b[^>]*>\s*([^<]*?)\s*</h1>", html) == ["Fences"]
    assert html.index("<h1") < html.index("Wooden fences.") < columns(html)
    assert html.count("Wooden fences.") == 1


def test_category_with_subcategories_has_its_heading_once_above_the_subcategories(client, shop):
    html = page(client, "fences")

    assert re.findall(r"<h1\b[^>]*>\s*([^<]*?)\s*</h1>", html) == ["Fences"]
    assert html.index("<h1") < columns(html)

