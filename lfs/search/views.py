import json

from django.apps import apps
from django.conf import settings
from django.core.paginator import EmptyPage
from django.core.paginator import InvalidPage
from django.core.paginator import Paginator
from django.urls import reverse
from django.db import connection
from django.db.models import BooleanField, Case, Q, QuerySet, Value, When
from django.http import HttpRequest, HttpResponse
from django.shortcuts import render
from django.template.loader import render_to_string
from django.utils.translation import ngettext

import lfs.catalog.utils
from lfs.catalog.models import Product
from lfs.catalog.settings import PRODUCT_WITH_VARIANTS, VARIANT
from lfs.core.utils import get_default_shop, lfs_pagination

SEARCH_FIELDS = ("name", "short_description", "description", "manufacturer__name", "sku_manufacturer")
# Longer search terms are cut: no product text needs more, and SQLite refuses LIKE patterns over 50,000 bytes.
MAX_QUERY_LENGTH = 200


def _contains_lookup() -> str:
    """The lookup for "contains, ignoring case": with unaccent on PostgreSQL with django.contrib.postgres."""
    if connection.vendor == "postgresql" and apps.is_installed("django.contrib.postgres"):
        return "unaccent__icontains"
    return "icontains"


def product_search_query(q: str) -> Q:
    """Return the filter for active products whose text fields, or those of an active variant, contain ``q``,
    ignoring case. Variants themselves are not returned; a product whose type is no longer "product with variants"
    is not found through the variants it still has stored.

    On PostgreSQL with django.contrib.postgres accents are ignored too (unaccent); other databases have no unaccent.
    """
    lookup = _contains_lookup()
    own = Q()
    in_variant = Q()
    for field in SEARCH_FIELDS:
        own |= Q(**{f"{field}__{lookup}": q})
        in_variant |= Q(**{f"variants__{field}__{lookup}": q})
    # Variants are found through their product, which is listed once; callers use distinct().
    return (
        Product.active_q()
        & ~Q(sub_type=VARIANT)
        & (own | (Q(sub_type=PRODUCT_WITH_VARIANTS, variants__active=True) & in_variant))
    )


def order_by_relevance(products: QuerySet[Product], q: str, sorting: str) -> QuerySet[Product]:
    """Order found ``products`` by relevance for ``q``: those whose name contains ``q`` first, then the others;
    within each, deliverable products (as ``Product.is_deliverable``) before not deliverable ones; then ``sorting``."""
    return products.annotate(
        name_matches=Case(
            When(Q(**{f"name__{_contains_lookup()}": q}), then=Value(True)),
            default=Value(False),
            output_field=BooleanField(),
        ),
        deliverable_first=Case(
            When(Product.deliverable_q(), then=Value(True)), default=Value(False), output_field=BooleanField()
        ),
    ).order_by("-name_matches", "-deliverable_first", sorting)


def livesearch(request: HttpRequest, template_name: str = "lfs/search/livesearch_results.html") -> HttpResponse:
    """Return the first five active products matching GET ``q`` (cut to MAX_QUERY_LENGTH characters) as rendered HTML
    inside JSON, for the search box."""
    q = request.GET.get("q", "")[:MAX_QUERY_LENGTH]

    if q == "":
        result = json.dumps(
            {
                "state": "failure",
            }
        )
    else:
        # Products
        temp = Product.objects.filter(product_search_query(q)).distinct()
        total = temp.count()
        products = temp[0:5]

        products = render_to_string(
            template_name,
            request=request,
            context={
                "products": products,
                "q": q,
                "total": total,
            },
        )

        result = json.dumps(
            {
                "state": "success",
                "products": products,
            }
        )
    return HttpResponse(result, content_type="application/json")


def search(request: HttpRequest, template_name: str = "lfs/search/search_results.html") -> HttpResponse:
    """Returns the search result according to given query (via get request, cut to MAX_QUERY_LENGTH characters)
    ordered by the customer's chosen sorting, else by relevance (``order_by_relevance`` with the shop's default
    sorting as tie-breaker), page ``start`` of it with the shop's product rows × cols per page.
    """
    q = request.GET.get("q", "")[:MAX_QUERY_LENGTH]

    if q == "":
        return render(
            request,
            template_name,
            {
                "q": q,
                "total": 0,
                "item_list_tracking": None,
            },
        )

    start = request.GET.get("start", 1)

    # Products
    products = Product.objects.filter(product_search_query(q)).distinct()
    amount_of_products = products.count()

    # Sorting: the customer's choice, else relevance with the shop's default sorting as tie-breaker
    sorting = request.session.get("sorting")
    if sorting:
        products = products.order_by(sorting)
    else:
        products = order_by_relevance(products, q, getattr(settings, "LFS_PRODUCTS_SORTING", "effective_price"))

    # A page holds as many products as a category of the shop's format.
    shop = get_default_shop(request)
    paginator = Paginator(products, shop.product_rows * shop.product_cols)

    try:
        current_page = paginator.page(start)
    except (EmptyPage, InvalidPage):
        current_page = paginator.page(paginator.num_pages)

    # Calculate urls
    pagination_data = lfs_pagination(request, current_page, url=reverse("lfs_search"))
    pagination_data["total_text"] = ngettext("%(count)d product", "%(count)d products", amount_of_products) % {
        "count": amount_of_products
    }

    tracking_products = [
        lfs.catalog.utils.resolve_product_for_search_list(request, product) for product in current_page.object_list
    ]
    item_list_tracking = lfs.catalog.utils.item_list_to_tracking_snapshot(
        request,
        tracking_products,
        list_id="search",
        list_name=q,
    )

    return render(
        request,
        template_name,
        {
            "products": current_page,
            "pagination": pagination_data,
            "q": q,
            "total": products.count(),
            "item_list_tracking": item_list_tracking,
        },
    )
