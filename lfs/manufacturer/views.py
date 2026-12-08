from typing import TypedDict

from django.conf import settings
from django.http import HttpRequest, HttpResponse
from django.utils.cache import patch_vary_headers
from django.urls import reverse
from django.shortcuts import render
from django.core.paginator import Paginator, EmptyPage, InvalidPage
from django.template.loader import render_to_string

from django.utils.translation import ngettext
from lfs.caching.utils import lfs_get_object_or_404
from lfs.manufacturer.models import Manufacturer
from lfs.core.utils import (
    MAX_LIST_PAGES,
    PRODUCT_LIST_HEADER,
    Pagination,
    lfs_pagination,
    pages_up_to,
    paginated_canonical_url,
)


def manufacturers(request, template_name="lfs/manufacturers/manufacturers.html"):
    """Display list of all manufacturers"""
    try:
        start = int((request.POST if request.method == "POST" else request.GET).get("start", 1))
    except (ValueError, TypeError):
        start = 1

    manufacturers = Manufacturer.objects.all()

    # prepare paginator
    paginator = Paginator(manufacturers, 25)

    try:
        current_page = paginator.page(start)
    except (EmptyPage, InvalidPage):
        current_page = paginator.page(paginator.num_pages)

    pagination_data = lfs_pagination(request, current_page, url=reverse("lfs_manufacturers"))

    count = manufacturers.count()

    pagination_data["total_text"] = ngettext("%(count)d manufacturer", "%(count)d manufacturers", count) % {
        "count": count
    }

    return render(
        request,
        template_name,
        {
            "canonical_url": paginated_canonical_url(request, pagination_data["url"], pagination_data),
            "pagination": pagination_data,
            "manufacturers": current_page.object_list,
            "all_manufacturers": manufacturers,  # pass it if someone doesn't want pagination
        },
    )


def manufacturer_view(
    request: HttpRequest, slug: str, template_name: str = "lfs/manufacturers/manufacturer.html"
) -> HttpResponse:
    """Show the manufacturer with ``slug`` and its active products.

    The products of page ``start`` (GET or POST) come with the pages before it (MAX_LIST_PAGES at most); a request of
    the theme's product list (header X-LFS-Product-List) gets the products of that page only. The answer varies by the
    header. Remembers the manufacturer in the session (``last_manufacturer``) for the breadcrumbs.
    """
    start = (request.POST if request.method == "POST" else request.GET).get("start", 1)
    manufacturer = lfs_get_object_or_404(Manufacturer, slug=slug)
    max_pages = 1 if request.headers.get(PRODUCT_LIST_HEADER) else MAX_LIST_PAGES
    products = _manufacturer_products(request, slug, start, max_pages=max_pages)

    # Set last visited manufacturer for later use, e.g. Display breadcrumbs,
    # selected menu points, etc.
    request.session["last_manufacturer"] = manufacturer.id

    response = render(
        request,
        template_name,
        {
            "manufacturer": manufacturer,
            "manufacturer_inline": products["html"],
            "canonical_url": paginated_canonical_url(request, manufacturer.get_absolute_url(), products["pagination"]),
        },
    )
    patch_vary_headers(response, [PRODUCT_LIST_HEADER])
    return response


def manufacturer_products(request, slug, start=1, template_name="lfs/manufacturers/products.html"):
    """Displays the products of the manufacturer with passed slug."""
    return _manufacturer_products(request, slug, start, template_name)["html"]


class ManufacturerProducts(TypedDict):
    """The rendered products of a manufacturer's page (_manufacturer_products) and its pagination."""

    html: str
    pagination: Pagination


def _manufacturer_products(
    request: HttpRequest,
    slug: str,
    start: int | str = 1,
    template_name: str = "lfs/manufacturers/products.html",
    max_pages: int = MAX_LIST_PAGES,
) -> ManufacturerProducts:
    """Returns the HTML and the pagination of a manufacturer's active products, sorted by the customer's sorting or
    the shop's default: those of the page ``start`` and of the pages before it, ``max_pages`` pages at most.

    The filters of category pages do not apply here: the page offers no way to see or reset them.
    """
    sorting = request.session.get("sorting") or getattr(settings, "LFS_PRODUCTS_SORTING", "effective_price")
    manufacturer = lfs_get_object_or_404(Manufacturer, slug=slug)

    # Calculates parameters for display.
    try:
        start = int(start)
    except (ValueError, TypeError):
        start = 1

    format_info = manufacturer.get_format_info()
    amount_of_rows = format_info["product_rows"]
    amount_of_cols = format_info["product_cols"]
    amount = amount_of_rows * amount_of_cols

    all_products = manufacturer.get_all_products().order_by(sorting)

    # prepare paginator
    paginator = Paginator(all_products, amount)

    try:
        current_page = paginator.page(start)
    except (EmptyPage, InvalidPage):
        current_page = paginator.page(paginator.num_pages)

    # Calculate products
    row = []
    products = []
    for i, (page_number, product) in enumerate(pages_up_to(current_page, max_pages)):
        if product.is_product_with_variants():
            default_variant = product.get_default_variant()
            if default_variant:
                product = default_variant

        image = None
        product_image = product.get_image()
        if product_image:
            image = product_image.image
        row.append(
            {
                "obj": product,
                "slug": product.slug,
                "name": product.get_name(),
                "image": image,
                "price_unit": product.price_unit,
                "price_includes_tax": product.price_includes_tax(request),
                "page": page_number,
            }
        )
        if (i + 1) % amount_of_cols == 0:
            products.append(row)
            row = []

    if len(row) > 0:
        products.append(row)

    amount_of_products = all_products.count()

    # Calculate urls
    pagination_data = lfs_pagination(request, current_page, url=manufacturer.get_absolute_url())
    pagination_data["range_start"] = max(1, current_page.number - max_pages + 1)

    pagination_data["total_text"] = ngettext("%(count)d product", "%(count)d products", amount_of_products) % {
        "count": amount_of_products
    }

    html = render_to_string(
        template_name,
        request=request,
        context={
            "manufacturer": manufacturer,
            "products": products,
            "amount_of_products": amount_of_products,
            "pagination": pagination_data,
            "all_products": all_products,
        },
    )

    return {"html": html, "pagination": pagination_data}
