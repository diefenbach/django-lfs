"""Lists of the management that load their rows page by page while they are scrolled, instead of showing page
numbers.

A list renders one page of its rows. The snippet manage/snippets/load_more.html after the rows asks for the next page
when it scrolls into view (or is clicked), and the view answers that request with only the rows of that page and the
snippet for the page after it (LoadOnScrollMixin). The request keeps the parameters of the page it comes from, so the
filters, the search and the sorting stay; a changed filter shows the list from its first page again. The sidebars of
the detail pages start at the page that holds the open item and can load the pages before it too. Without
JavaScript the snippet is a link to the next page.
"""

from collections.abc import Sequence
from typing import Any

from django.core.paginator import EmptyPage, Page, PageNotAnInteger, Paginator
from django.db.models import Model, QuerySet
from django.http import Http404, HttpRequest

# The parameter of the page to show.
PAGE = "page"

# The number of entries a page of a list shows, the same in every list of the management.
LIST_PAGE_SIZE = 50

# The number of entries a page of a detail page's sidebar shows, the same in every sidebar.
SIDEBAR_PAGE_SIZE = 50


def is_rows_request(request: HttpRequest) -> bool:
    """Whether the request is the snippet's request for a further page of a list's rows, which is answered with the
    rows only (and not, like a link to a page without JavaScript, with the whole page)."""
    return request.headers.get("HX-Request") == "true" and PAGE in request.GET


def get_page(
    request: HttpRequest,
    items: "QuerySet[Any] | Sequence[Model]",
    per_page: int,
    current: Model | None = None,
) -> Page:
    """Return the page of ``items`` the request asks for by its ``page`` parameter.

    Without one it is the first page or, with ``current``, the page that holds the open item (the first page if the
    list does not hold it). A page that is not a number or beyond the last is the nearest page for a whole page, and
    raises Http404 for a request of the rows only, so that no rows are shown twice.
    """
    paginator = Paginator(items, per_page)
    number = request.GET.get(PAGE)
    if is_rows_request(request):
        try:
            return paginator.page(number)
        except (EmptyPage, PageNotAnInteger):
            raise Http404("No such page")
    if number is None and current is not None:
        number = _position(items, current.pk) // per_page + 1
    return paginator.get_page(number)


def _position(items: "QuerySet[Any] | Sequence[Model]", pk: Any) -> int:
    """The index of the item with the primary key ``pk`` in ``items``, 0 if they do not hold it. One query for a
    queryset, however long the list is."""
    pks = list(items.values_list("pk", flat=True)) if isinstance(items, QuerySet) else [item.pk for item in items]
    return pks.index(pk) if pk in pks else 0


class LoadOnScrollMixin:
    """For a template view with a list that loads on scroll: answers the request for a further page of the list's
    rows (is_rows_request) with ``rows_template_name`` instead of the whole page."""

    rows_template_name: str

    def get_template_names(self) -> list[str]:
        """The rows' template for a request of the rows only, otherwise the view's own."""
        if is_rows_request(self.request):  # type: ignore[attr-defined]
            return [self.rows_template_name]
        return super().get_template_names()  # type: ignore[misc]
