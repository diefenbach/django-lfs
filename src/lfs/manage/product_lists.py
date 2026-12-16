"""The products offered on the management pages that pick products into a list by drag and drop (topsellers,
featured products, a product's accessories and related products, the products of a category; see product-lists.js),
and the picked products of a list that is too long to show at once (the products of a category).

The products offered are filtered by a search, a category and whether they are active, and load page by page while
they are scrolled. Each page keeps their filters in the session under its own prefix, so the next pages and the page
shown after saving use them too. The picked products of a long list are searched and load page by page as well.
"""

from collections.abc import Iterable
from typing import Literal, TypedDict

from django.core.paginator import EmptyPage, Page, Paginator
from django.db.models import Q, QuerySet
from django.http import HttpRequest, QueryDict

from lfs.caching.utils import lfs_get_object_or_404
from lfs.catalog.models import Category, Product
from lfs.catalog.settings import VARIANT
from lfs.marketing import product_lists
from lfs.marketing.product_lists import CategoryChoice

PAGE_SIZE = 50


class OfferedProducts(TypedDict):
    """The context of the offered products for the templates manage/snippets/product_list_*.html."""

    list_prefix: str
    filter: str
    category_filter: str | None
    only_active: bool
    page: Page | Literal[0]
    paginator: Paginator
    total: int
    categories: list[CategoryChoice]


def offered_products(
    request: HttpRequest, prefix: str, exclude: Iterable[int], products: QuerySet[Product] | None = None
) -> OfferedProducts:
    """Return the products to pick from, without those with the ids in ``exclude``, sorted by the name shown, with
    the filters of the request and the categories to filter by. ``products`` limits them (all products by default).

    The request sends the search as "filter", the category as "<prefix>_category_filter" and the active switch as
    "<prefix>_only_active". A request with "page" or "keep-filters" takes the filters it does not send from the
    session; the filters are stored in the session under the prefix. A page beyond the last is 0. Raises Http404 for
    an unknown category."""
    data = request.GET
    session = request.session
    search_key, category_key, active_key = f"{prefix}_filter", f"{prefix}_category_filter", f"{prefix}_only_active"
    if data.get("keep-filters") or data.get("page"):
        search = data.get("filter", session.get(search_key))
        category_filter = data.get(category_key, session.get(category_key))
        only_active = _only_active(data, active_key, session.get(active_key, True))
    else:
        search = data.get("filter")
        category_filter = data.get(category_key)
        only_active = _only_active(data, active_key, True)
    session[search_key] = search
    session[category_key] = category_filter
    session[active_key] = only_active

    filters = _search(search) if search else Q()
    if only_active:
        filters &= Product.active_q()
    if category_filter == "None":
        filters &= Q(categories=None)
    elif category_filter and category_filter != "All":
        category = lfs_get_object_or_404(Category, pk=category_filter)
        filters &= Q(categories__in=[category, *category.get_all_children()])

    if products is None:
        products = Product.objects.all()
    products = product_lists.by_shown_name(products.filter(filters).exclude(pk__in=list(exclude)))
    paginator = Paginator(products, PAGE_SIZE)
    try:
        page: Page | Literal[0] = paginator.page(data.get("page", 1))
    except EmptyPage:
        page = 0
    return {
        "list_prefix": prefix,
        "filter": search or "",
        "category_filter": category_filter,
        "only_active": only_active,
        "page": page,
        "paginator": paginator,
        "total": products.count(),
        "categories": product_lists.category_choices(),
    }


class PickedProducts(TypedDict):
    """The context of the picked products of a long list for manage/snippets/product_list_picked.html."""

    listed: list[Product]
    picked_page: Page | Literal[0]
    picked_filter: str


def picked_products(request: HttpRequest, products: QuerySet[Product]) -> PickedProducts:
    """Return a page of the picked ``products``, sorted by the name shown, found by the search the request sends as
    "picked_filter" (as the products offered are) and on the page it sends as "picked_page". A page beyond the last
    is 0."""
    search = request.GET.get("picked_filter", "").strip()
    if search:
        products = products.filter(_search(search))
    paginator = Paginator(product_lists.by_shown_name(products), PAGE_SIZE)
    try:
        page: Page | Literal[0] = paginator.page(request.GET.get("picked_page", 1))
    except EmptyPage:
        page = 0
    return {"listed": list(page or []), "picked_page": page, "picked_filter": search}


def _search(search: str) -> Q:
    """Find products by name or SKU, and variants also by the name or SKU of their parent that they show."""
    return (
        Q(name__icontains=search)
        | Q(sku__icontains=search)
        | Q(sub_type=VARIANT) & Q(active_sku=False) & Q(parent__sku__icontains=search)
        | Q(sub_type=VARIANT) & Q(active_name=False) & Q(parent__name__icontains=search)
    )


def _only_active(data: QueryDict, key: str, default: bool) -> bool:
    """Whether to offer only active products. The switch sends a hidden "0" and, when it is on, also "1" (htmx puts
    the switch's own value first, the form after it), so a "1" means on in any order; without either the default
    applies."""
    values = data.getlist(key)
    return "1" in values if values else default
