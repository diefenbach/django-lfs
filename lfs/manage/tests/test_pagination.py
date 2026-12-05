"""The pagination snippet of the management interface links to the pages of a list, either by a URL name or, for a
view without a URL name of its own (an add-on's product tab), by a URL given ready-made."""

from django.core.paginator import Paginator
from django.template.loader import render_to_string
from django.test import RequestFactory


def pagination(**context) -> str:
    """Render the snippet for page 2 of 3, requested with a filter that the links must keep."""
    page = Paginator(range(30), 10).page(2)
    request = RequestFactory().get("/", {"filter": "board", "page": "2"})
    return render_to_string("manage/snippets/pagination.html", {"page_obj": page, "request": request, **context})


def test_links_go_to_the_given_url():
    html = pagination(url="/manage/product/7/tabs/samples/")

    for number in (1, 3):
        assert f'href="/manage/product/7/tabs/samples/?filter=board&page={number}"' in html


def test_links_with_htmx_go_to_the_given_url():
    html = pagination(url="/manage/product/7/tabs/samples/", htmx_target="#list", htmx_swap="outerHTML")

    assert 'hx-get="/manage/product/7/tabs/samples/?filter=board&page=3"' in html


def test_links_go_to_the_url_name_with_its_argument():
    html = pagination(url_name="lfs_manage_product_related", url_params=7)

    assert 'href="/manage/product/7/related/?filter=board&page=3"' in html
