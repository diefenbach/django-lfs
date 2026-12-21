import math
import json
from decimal import Decimal
from typing import TypedDict
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from django.conf import settings
from django.contrib import messages
from django.core.cache import cache
from django.core.paginator import Paginator, EmptyPage, InvalidPage
from django.urls import reverse
from django.utils.cache import patch_vary_headers
from django.utils.http import content_disposition_header, url_has_allowed_host_and_scheme
from django.http import Http404
from django.http import HttpRequest
from django.http import HttpResponse
from django.http import HttpResponseBadRequest
from django.http import HttpResponseRedirect
from django.shortcuts import render
from django.template.loader import render_to_string
from django.utils.safestring import SafeString, mark_safe
from django.utils.translation import gettext_lazy as _, ngettext_lazy as __
from django.middleware.csrf import get_token

import lfs.catalog.utils
import lfs.core.utils
import lfs.utils.misc
from lfs.core.money import round_money, to_decimal, to_quantity

from lfs.cart.views import add_to_cart
from lfs.caching.utils import lfs_get_object_or_404, get_cache_group_id
from lfs.catalog.models import Category
from lfs.catalog.models import File
from lfs.catalog.models import Product
from lfs.catalog.models import ProductPropertyValue
from lfs.catalog.models import Property
from lfs.catalog.models import PropertyOption
from lfs.catalog.settings import CONTENT_PRODUCTS
from lfs.catalog.settings import PROPERTY_VALUE_TYPE_DEFAULT
from lfs.catalog.settings import SELECT
from lfs.catalog.settings import SORTING_MAP
from lfs.core.utils import PRODUCT_LIST_HEADER, LazyEncoder, Pagination, lfs_pagination
from lfs.core.templatetags import lfs_tags
from lfs.manufacturer.models import Manufacturer
from lfs.shipping.utils import get_product_delivery_time
from lfs.settings import lfs_setting


def file_download(request, language=None, file_id=None):
    """Delivers files to the browser."""
    download_file = lfs_get_object_or_404(File, pk=file_id)
    response = HttpResponse(download_file.file, content_type="application/binary")
    # Quoted, or encoded for non-ASCII titles, so that spaces and umlauts reach the browser as part of the name.
    response["Content-Disposition"] = content_disposition_header(as_attachment=True, filename=download_file.title)

    return response


def select_variant(request: HttpRequest) -> HttpResponse:
    """This is called via an ajax call if the combination of properties are
    changed.

    Raises Http404 if ``variant_id`` names no product.
    """
    variant_id = request.POST.get("variant_id")
    variant = lfs_get_object_or_404(Product, pk=variant_id)
    msg = _("The product has been changed according to your selection.")

    result = json.dumps(
        {
            "product": product_inline(request, variant),
            "message": msg,
        },
        cls=LazyEncoder,
    )

    return HttpResponse(result, content_type="application/json")


def calculate_packing(
    request: HttpRequest,
    product_id: str,
    quantity: Decimal | int | None = None,
    with_properties: bool = False,
    as_string: bool = False,
    template_name: str = "lfs/catalog/packing_result.html",
) -> HttpResponse | str:
    """Calculates the actual amount of pieces to buy on base on packing
    information.

    Returns the rendered HTML if ``as_string`` is set, else a JSON response. Raises Http404 if ``product_id`` names no product.
    """
    product = lfs_get_object_or_404(Product, pk=product_id)

    if quantity is None:
        # As the cart reads it when the product is added: what is no finite number counts as 1.
        quantity = product.get_clean_quantity_value(request.POST.get("quantity"), allow_zero=True)

    packing_amount, packing_unit = product.get_packing_info()

    try:
        packs = math.ceil(round(to_quantity(quantity) / to_quantity(packing_amount), 1))
        real_quantity = packs * to_quantity(packing_amount)
        price = product.get_price_gross(request, with_properties=with_properties, amount=quantity)
        price += _calculate_property_price(request)
        price = round_money(price * real_quantity)
    except TypeError:  # no packing unit
        packs = 0.0
        real_quantity = 0.0
        price = Decimal("0.00")

    html = render_to_string(
        template_name,
        request=request,
        context={
            "price": price,
            "product": product,
            "packs": int(packs),
            "real_quantity": real_quantity,
            "unit": packing_unit,
        },
    )

    if as_string:
        return html

    result = json.dumps(
        {
            "html": html,
        },
        cls=LazyEncoder,
    )

    return HttpResponse(result, content_type="application/json")


def calculate_price(request: HttpRequest, product_id: str) -> HttpResponse:
    """Calculates the price of the product on base of choosen properties after
    a customer has selected a property on product view.

    Raises Http404 if ``product_id`` names no product.
    """
    product = lfs_get_object_or_404(Product, pk=product_id)
    property_price = _calculate_property_price(request)

    if product.for_sale:
        for_sale_standard_price = product.get_standard_price(request, with_properties=False)
        for_sale_standard_price += property_price

        for_sale_price = product.get_for_sale_price(request, with_properties=False)
        for_sale_price += property_price
    else:
        for_sale_standard_price = Decimal("0.00")
        for_sale_price = Decimal("0.00")

    price = product.get_price(request, with_properties=False)
    price += property_price

    if product.get_active_packing_unit():
        packing_result = calculate_packing(request, product_id, with_properties=True, as_string=True)
    else:
        packing_result = ""

    result = json.dumps(
        {
            "price": lfs_tags.currency(price, request),
            "for-sale-standard-price": lfs_tags.currency(for_sale_standard_price),
            "for-sale-price": lfs_tags.currency(for_sale_price),
            "packing-result": packing_result,
            "message": _("Price has been changed according to your selection."),
        },
        cls=LazyEncoder,
    )

    return HttpResponse(result, content_type="application/json")


def select_variant_from_properties(request: HttpRequest) -> HttpResponse:
    """
    This is called via an ajax call if the combination of properties are
    changed.

    Answers with an empty response if ``product_id`` names no product (or is no id at all).
    """
    product_id = request.POST.get("product_id")

    try:
        variant = Product.objects.get(pk=product_id)
    except (Product.DoesNotExist, ValueError):
        return HttpResponse("")
    else:
        product = variant.parent

    options = lfs.utils.misc.parse_properties(request)
    variant = product.get_variant(options)

    if variant is None:
        msg = _("The chosen combination of properties is not deliverable.")
        variant = product.get_default_variant()
    else:
        msg = _("The product has been changed according to your selection.")

    result = json.dumps(
        {
            "product": product_inline(request, variant),
            "message": msg,
        },
        cls=LazyEncoder,
    )

    return HttpResponse(result, content_type="application/json")


def set_number_filter(request: HttpRequest) -> HttpResponse:
    """Saves the number filter (``min`` and ``max`` of a property) to the session and redirects to the category.

    Answers with 400 and leaves the filter unchanged if ``min`` or ``max`` is not a number.
    """
    try:
        pmin = lfs.core.utils.atof(request.POST.get("min", 1))
        pmax = lfs.core.utils.atof(request.POST.get("max", 1))
    except ValueError:
        return HttpResponseBadRequest()

    product_filter = request.session.get("product-filter", {})
    if product_filter.get("number-filter") is None:
        product_filter["number-filter"] = {}

    property_id = request.POST.get("property_id")
    property_group_id = request.POST.get("property_group_id")
    category_slug = request.POST.get("category_slug")

    key = "{0}_{1}".format(property_group_id, property_id)

    product_filter["number-filter"][key] = {
        "property_id": property_id,
        "property_group_id": property_group_id,
        "value": [pmin, pmax],
    }
    request.session["product-filter"] = product_filter

    url = reverse("lfs_category", kwargs={"slug": category_slug})
    return HttpResponseRedirect(url)


def set_filter(request, category_slug, property_group_id, property_id, value=None):
    """Saves the given filter to session. Redirects to the category with given
    slug.
    """
    product_filter = request.session.get("product-filter", {})
    if product_filter.get("select-filter") is None:
        product_filter["select-filter"] = {}

    key = "{0}_{1}".format(property_group_id, property_id)
    if key in product_filter["select-filter"].keys():
        filter_dict = product_filter["select-filter"][key]
        options = filter_dict["value"].split("|")
        if value in options:
            options.remove(value)
        else:
            options.append(value)

        if options:
            product_filter["select-filter"][key]["value"] = "|".join(options)
        else:
            del product_filter["select-filter"][key]
    else:
        product_filter["select-filter"][key] = {
            "value": value,
            "property_id": property_id,
            "property_group_id": property_group_id,
        }

    if not product_filter.get("select-filter"):
        del product_filter["select-filter"]

    request.session["product-filter"] = product_filter

    url = reverse("lfs_category", kwargs={"slug": category_slug})
    return HttpResponseRedirect(url)


def set_price_filter(request, category_slug):
    """Saves the given price filter to session. Redirects to the category with
    given slug.
    """
    req = request.POST if request.method == "POST" else request.GET
    try:
        min_val = lfs.core.utils.atof(req.get("min", "0"))
    except ValueError:
        min_val = 0

    try:
        max_val = lfs.core.utils.atof(req.get("max", "99999"))
    except ValueError:
        max_val = 0

    try:
        float(min_val)
    except (TypeError, ValueError):
        min_val = "0"

    try:
        float(max_val)
    except (TypeError, ValueError):
        max_val = "0"

    request.session["price-filter"] = {"min": min_val, "max": max_val}

    url = reverse("lfs_category", kwargs={"slug": category_slug})
    return HttpResponseRedirect(url)


def set_manufacturer_filter(request, category_slug, manufacturer_id):
    """Saves the given manufacturer filter to session. Redirects to the category with given slug."""
    try:
        manufacturer_id = int(manufacturer_id)
        if Manufacturer.objects.filter(pk=manufacturer_id).exists():
            mf = request.session.get("manufacturer-filter", [])
            if manufacturer_id not in mf:
                mf.append(manufacturer_id)
            request.session["manufacturer-filter"] = mf
    except (ValueError, TypeError):
        pass

    url = reverse("lfs_category", kwargs={"slug": category_slug})
    return HttpResponseRedirect(url)


def reset_price_filter(request, category_slug):
    """Resets the price filter. Redirects to the category with given slug."""
    if "price-filter" in request.session:
        del request.session["price-filter"]

    url = reverse("lfs_category", kwargs={"slug": category_slug})
    return HttpResponseRedirect(url)


def reset_filter(request, category_slug, property_group_id, property_id):
    """Resets product filter with given property id. Redirects to the category
    with given slug.
    """
    if "product-filter" in request.session:
        key = "{0}_{1}".format(property_group_id, property_id)
        try:
            del request.session["product-filter"].get("select-filter", {})[key]
        except KeyError:
            pass

        if not request.session["product-filter"].get("select-filter"):
            try:
                del request.session["product-filter"]["select-filter"]
            except KeyError:
                pass

        request.session.modified = True

    url = reverse("lfs_category", kwargs={"slug": category_slug})
    return HttpResponseRedirect(url)


def reset_manufacturer_filter(request, category_slug, manufacturer_id):
    if "manufacturer-filter" in request.session:
        if int(manufacturer_id) in request.session["manufacturer-filter"]:
            request.session["manufacturer-filter"].remove(int(manufacturer_id))
            request.session["manufacturer-filter"] = request.session["manufacturer-filter"]

    url = reverse("lfs_category", kwargs={"slug": category_slug})
    return HttpResponseRedirect(url)


def reset_all_manufacturer_filter(request, category_slug):
    if "manufacturer-filter" in request.session:
        del request.session["manufacturer-filter"]

    url = reverse("lfs_category", kwargs={"slug": category_slug})
    return HttpResponseRedirect(url)


def reset_number_filter(request, category_slug, property_group_id, property_id):
    """Resets product filter with given property id. Redirects to the category
    with given slug.
    """
    key = "{0}_{1}".format(property_group_id, property_id)
    product_filter = request.session.get("product-filter", {})
    number_filter = product_filter.get("number-filter", {})
    if key in number_filter:
        del number_filter[key]
        if not number_filter:
            del product_filter["number-filter"]
        request.session["product-filter"] = product_filter

    url = reverse("lfs_category", kwargs={"slug": category_slug})
    return HttpResponseRedirect(url)


def reset_all_filter(request, category_slug):
    """Resets all product filter. Redirects to the category with given slug."""
    if "product-filter" in request.session:
        del request.session["product-filter"]

    if "price-filter" in request.session:
        del request.session["price-filter"]

    if "manufacturer-filter" in request.session:
        del request.session["manufacturer-filter"]

    url = reverse("lfs_category", kwargs={"slug": category_slug})
    return HttpResponseRedirect(url)


def set_sorting(request: HttpRequest) -> HttpResponseRedirect:
    """Store the posted sorting in the session and go back to the page the customer came from.

    Only the sortings of ``SORTING_MAP`` are kept, since the pages pass it to ``order_by``; an empty one removes it.
    Goes back to the referring page only when it belongs to the shop, else to the start page.
    """
    sorting = request.POST.get("sorting", "")
    if sorting == "":
        request.session.pop("sorting", None)
    elif sorting in {item["default"] for item in SORTING_MAP}:
        request.session["sorting"] = sorting

    referer = request.META.get("HTTP_REFERER", "")
    if not url_has_allowed_host_and_scheme(referer, {request.get_host()}, require_https=request.is_secure()):
        referer = "/"
    return HttpResponseRedirect(_first_page_url(referer))


def _first_page_url(url: str) -> str:
    """``url`` without its page parameter (``start``): a changed sorting shows a list from its first page."""
    parts = urlsplit(url)
    query = [(key, value) for key, value in parse_qsl(parts.query, keep_blank_values=True) if key != "start"]
    return urlunsplit(parts._replace(query=urlencode(query)))


def category_view(
    request: HttpRequest, slug: str, template_name: str = "lfs/catalog/category_base.html"
) -> HttpResponse:
    """Show the category with ``slug``: its products page by page or its subcategories.

    The products of page ``start`` (GET or POST) come with the pages before it (MAX_LIST_PAGES at most), so a list
    opened at a later page reads like the one the visitor scrolled through. A request of the theme's product list
    (header X-LFS-Product-List) gets the products of that page only, without the rest of the page; both answers vary
    by the header. Remembers the category in the session (``last_category``) and forgets the last manufacturer.
    """
    start = (request.POST if request.method == "POST" else request.GET).get("start", 1)
    category = lfs_get_object_or_404(Category, slug=slug)
    if category.get_content() == CONTENT_PRODUCTS:
        # A further page for the product list (product_list.js) is that page only; a page opened by its URL shows
        # the pages before it too.
        max_pages = 1 if request.headers.get(PRODUCT_LIST_HEADER) else lfs.core.utils.MAX_LIST_PAGES
        inline_dict = category_products(request, slug, start, max_pages=max_pages)
    else:
        inline_dict = category_categories(request, slug)

    inline = inline_dict["html"]
    pagination_data = inline_dict["pagination_data"]
    if request.headers.get(PRODUCT_LIST_HEADER):
        # A further page of the products for the theme's product list (product_list.js): the list only.
        response = HttpResponse(inline)
        patch_vary_headers(response, [PRODUCT_LIST_HEADER])
        return response
    # Set last visited category for later use, e.g. Display breadcrumbs,
    # selected menu points, etc.
    request.session["last_category"] = category.id
    if "last_manufacturer" in request.session:
        del request.session["last_manufacturer"]

    # TODO: Factor top_category out to a inclusion tag, so that people can
    # omit if they don't need it.

    response = render(
        request,
        template_name,
        {
            "category": category,
            "canonical_url": lfs.core.utils.paginated_canonical_url(
                request, category.get_absolute_url(), pagination_data
            ),
            "category_inline": inline,
            "top_category": lfs.catalog.utils.get_current_top_category(request, category),
            "pagination": (request.POST if request.method == "POST" else request.GET).get("start", 0),
            "pagination_data": pagination_data,
            "item_list_tracking": inline_dict.get("item_list_tracking"),
        },
    )
    patch_vary_headers(response, [PRODUCT_LIST_HEADER])
    return response


def category_categories(request, slug, start=0, template_name="lfs/catalog/categories/category/default.html"):
    """Displays the child categories of the category with passed slug.

    This view is called if the user chooses a template that is situated in settings.CATEGORY_PATH ".
    """
    cache_key = "%s-category-categories-2-%s" % (settings.CACHE_MIDDLEWARE_KEY_PREFIX, slug)

    result = cache.get(cache_key)
    if result is not None:
        return result

    category = lfs_get_object_or_404(Category, slug=slug)

    format_info = category.get_format_info()
    amount_of_cols = format_info["category_cols"]

    categories = []
    row = []
    for i, children in enumerate(category.get_children()):
        row.append(children)
        if (i + 1) % amount_of_cols == 0:
            categories.append(row)
            row = []

    if len(row) > 0:
        categories.append(row)
    render_template = category.get_template_name()

    if render_template is not None:
        template_name = render_template

    result_html = render_to_string(
        template_name,
        request=request,
        context={
            "category": category,
            "categories": categories,
        },
    )

    result = {"pagination_data": {"current_page": 1, "total_pages": 1, "getparam": "start"}, "html": result_html}

    cache.set(cache_key, result)
    return result


class CategoryProducts(TypedDict):
    """The rendered products of a category page (category_products), cached per page, sorting and filters."""

    html: str
    pagination_data: Pagination
    item_list_tracking: dict | None


def category_products(
    request: HttpRequest,
    slug: str,
    start: int | str = 1,
    template_name: str = "lfs/catalog/categories/product/default.html",
    max_pages: int = 1,
) -> CategoryProducts:
    """Displays the products of the category with passed slug: those of the page ``start`` and of the pages before
    it, ``max_pages`` pages at most.

    This view is called if the user chooses a template that is situated in settings.PRODUCT_PATH ".
    """
    # Resets the product filters if the user navigates to another category.
    # TODO: Is this what a customer would expect?
    last_category_id = request.session.get("last_category")
    try:
        last_category = Category.objects.get(pk=last_category_id)
    except Category.DoesNotExist:
        last_category = None

    if (last_category is None) or (last_category.slug != slug):
        if "product-filter" in request.session:
            del request.session["product-filter"]
        if "price-filter" in request.session:
            del request.session["price-filter"]
        if "manufacturer-filter" in request.session:
            del request.session["manufacturer-filter"]

    sorting = request.session.get("sorting", lfs_setting("LFS_PRODUCTS_SORTING"))

    product_filter = request.session.get("product-filter", {})

    cache_key = "%s-category-products-2-%s" % (settings.CACHE_MIDDLEWARE_KEY_PREFIX, slug)
    sub_cache_key = "%s-2-start-%s-pages-%s-sorting-%s" % (
        settings.CACHE_MIDDLEWARE_KEY_PREFIX,
        start,
        max_pages,
        sorting,
    )

    filter_key = ["%s-%s" % (i[0], i[1]) for i in product_filter.items()]
    if filter_key:
        sub_cache_key += "-%s" % "-".join(filter_key)

    price_filter = request.session.get("price-filter")
    if price_filter:
        sub_cache_key += "-%s-%s" % (price_filter["min"], price_filter["max"])

    manufacturer_filter = request.session.get("manufacturer-filter")
    if manufacturer_filter:
        sub_cache_key += "-%s" % ",".join(map(str, manufacturer_filter))

    temp = cache.get(cache_key)
    if temp is not None:
        try:
            return temp[sub_cache_key]
        except KeyError:
            pass
    else:
        temp = dict()

    category = lfs_get_object_or_404(Category, slug=slug)

    # Calculates parameters for display.
    try:
        start = int(start)
    except (ValueError, TypeError):
        start = 1

    format_info = category.get_format_info()
    amount_of_rows = format_info["product_rows"]
    amount_of_cols = format_info["product_cols"]
    amount = amount_of_rows * amount_of_cols

    all_products = lfs.catalog.utils.get_filtered_products_for_category(
        category, product_filter, price_filter, sorting, manufacturer_filter
    )
    all_products = all_products.select_related("parent")

    # prepare paginator
    paginator = Paginator(all_products, amount)

    try:
        current_page = paginator.page(start)
    except (EmptyPage, InvalidPage):
        current_page = paginator.page(paginator.num_pages)

    # Calculate products
    row = []
    products = []
    tracking_products = []
    for i, (page_number, product) in enumerate(lfs.core.utils.pages_up_to(current_page, max_pages)):
        display_product = lfs.catalog.utils.resolve_product_for_category_list(request, product)
        tracking_products.append(display_product)
        product = display_product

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
                "price_unit": product.get_price_unit(),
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
    pagination_data = lfs_pagination(request, current_page, url=category.get_absolute_url())
    pagination_data["range_start"] = max(1, current_page.number - max_pages + 1)

    pagination_data["total_text"] = __("%(count)d product", "%(count)d products", amount_of_products) % {
        "count": amount_of_products
    }

    render_template = category.get_template_name()
    if render_template is not None:
        template_name = render_template

    template_data = {
        "category": category,
        "products": products,
        "amount_of_products": amount_of_products,
        "pagination": pagination_data,
    }

    result_html = render_to_string(template_name, request=request, context=template_data)

    result: CategoryProducts = {
        "pagination_data": pagination_data,
        "html": result_html,
        "item_list_tracking": lfs.catalog.utils.item_list_to_tracking_snapshot(
            request,
            tracking_products,
            list_id=category.slug,
            list_name=category.name,
        ),
    }

    temp[sub_cache_key] = result
    cache.set(cache_key, temp)

    return result


def product_view(request, slug, template_name="lfs/catalog/product_base.html"):
    """Main view to display a product."""
    product = lfs_get_object_or_404(Product, slug=slug)

    if (request.user.is_superuser or product.is_active()) is False:
        raise Http404()

    # Store recent products for later use
    recent = request.session.get("RECENT_PRODUCTS", [])
    if slug in recent:
        recent.remove(slug)
    recent.insert(0, slug)
    if len(recent) > lfs_setting("LFS_RECENT_PRODUCTS_LIMIT"):
        recent = recent[: lfs_setting("LFS_RECENT_PRODUCTS_LIMIT") + 1]
    request.session["RECENT_PRODUCTS"] = recent

    product_page_url = request.build_absolute_uri(product.get_absolute_url())
    canonical_url = product_page_url
    if product.is_variant():
        variant_canonical = product.parent.get_variant_for_category(request)
        canonical_url = request.build_absolute_uri(product.parent.get_absolute_url())
    else:
        variant_canonical = product

    display_product = lfs.catalog.utils.get_display_product(request, product)
    product_image = display_product.get_image()
    product_image_url = product_image.image.url if product_image and product_image.image else None

    result = render(
        request,
        template_name,
        {
            "product_inline": product_inline(request, product),
            "variant_canonical": variant_canonical,
            "product": product,
            "canonical_url": canonical_url,
            "product_page_url": product_page_url,
            "product_image_url": request.build_absolute_uri(product_image_url) if product_image_url else None,
            "product_tracking": lfs.catalog.utils.product_to_tracking_snapshot(request, display_product),
        },
    )

    return result


# Rendered in place of the CSRF token into the cached product inline and replaced per request, so the cache never
# holds one visitor's token for the next one.
CSRF_TOKEN_PLACEHOLDER = "__lfs_csrf_token__"  # noqa: S105 - a placeholder, not a password


def _insert_csrf_token(request: HttpRequest, html: str) -> SafeString:
    """Replace the CSRF placeholder in the rendered (safe) ``html`` with the token of ``request``.

    ``get_token`` also makes the CSRF middleware set the matching cookie on the response.
    """
    return mark_safe(html.replace(CSRF_TOKEN_PLACEHOLDER, get_token(request)))  # noqa: S308 - html is rendered (escaped) already, the token is alphanumeric


def product_inline(
    request: HttpRequest, product: Product, template_name: str = "lfs/catalog/products/product_inline.html"
) -> SafeString:
    """
    Part of the product view, which displays the actual data of the product.

    This is factored out to be able to better cached and in might in future used
    used to be updated via ajax requests. The HTML is cached with a placeholder instead of the CSRF token, which is
    inserted per request.
    """
    pid = product.get_parent().pk
    properties_version = get_cache_group_id("global-properties-version")
    group_id = "%s-%s" % (properties_version, get_cache_group_id("properties-%s" % pid))
    cache_key = "%s-%s-product-inline-%s-%s" % (
        settings.CACHE_MIDDLEWARE_KEY_PREFIX,
        group_id,
        request.user.is_superuser,
        product.id,
    )
    result = cache.get(cache_key)
    if result is not None:
        return _insert_csrf_token(request, result)

    product = lfs.catalog.utils.get_display_product(request, product)

    properties = []
    variants = []

    display_variants_list = True
    if product.is_variant():
        parent = product.parent
        properties = parent.get_all_properties(variant=product)

        if parent.variants_display_type != SELECT:
            variants = parent.get_variants()
        else:
            variants = parent.get_variants()
            display_variants_list = False

    elif product.is_configurable_product():
        for property_dict in product.get_configurable_properties():
            property_group = property_dict["property_group"]
            prop = property_dict["property"]
            options = []
            try:
                ppv = ProductPropertyValue.objects.get(
                    product=product, property_group=property_group, property=prop, type=PROPERTY_VALUE_TYPE_DEFAULT
                )
                ppv_value = ppv.value
            except ProductPropertyValue.DoesNotExist:
                ppv = None
                ppv_value = ""

            for property_option in prop.options.all():
                if ppv_value == str(property_option.id):
                    selected = True
                else:
                    selected = False

                options.append(
                    {
                        "id": property_option.id,
                        "name": property_option.name,
                        "price": property_option.price,
                        "selected": selected,
                    }
                )
            properties.append(
                {
                    "obj": prop,
                    "id": prop.id,
                    "name": prop.name,
                    "title": prop.title,
                    "unit": prop.unit,
                    "display_price": prop.display_price,
                    "options": options,
                    "value": ppv_value,
                    "property_group": property_group,
                    "property_group_id": property_group.id if property_group else 0,
                }
            )

    if product.get_template_name() is not None:
        template_name = product.get_template_name()

    if product.get_active_packing_unit():
        packing_result = calculate_packing(request, product.id, 1, True, True)
    else:
        packing_result = ""

    # attachments
    attachments = product.get_attachments()

    average_rating, review_count = product.get_average_rating()
    delivery_time = get_product_delivery_time(request, product).as_days()

    result = render_to_string(
        template_name,
        request=request,
        context={
            "product": product,
            "variants": variants,
            "product_accessories": product.get_accessories(),
            "properties": properties,
            "packing_result": packing_result,
            "attachments": attachments,
            "quantity": product.get_clean_quantity(1),
            "price_includes_tax": product.price_includes_tax(request),
            "price_unit": product.get_price_unit(),
            "unit": product.get_unit(),
            "display_variants_list": display_variants_list,
            "for_sale": product.get_for_sale(),
            # for schema.org
            "average_rating": average_rating,
            "review_count": review_count,
            "delivery_time": delivery_time,
            "csrf_token": CSRF_TOKEN_PLACEHOLDER,
        },
    )

    cache.set(cache_key, result)
    return _insert_csrf_token(request, result)


def product_form_dispatcher(request):
    """Dispatches to the added-to-cart view or to the selected variant.

    This is needed as the product form can have several submit buttons:
       - The add-to-cart button
       - The switch to the selected variant button (only in the case the
         variants of of the product are displayed as select box. This may change
         in future, when the switch may made with an ajax request.)
    """
    data = request.POST if request.method == "POST" else request.GET
    if data.get("action") in ("add-to-cart", "add-sample-to-cart"):
        return add_to_cart(request)
    else:
        product_id = data.get("product_id")
        product = lfs_get_object_or_404(Product, pk=product_id)

        options = lfs.utils.misc.parse_properties(request)
        variant = product.get_variant(options)

        if variant is None:
            variant = product.get_default_variant()
            if variant is None:
                # A product without variants (or a variant itself) has nothing to switch to.
                return HttpResponseRedirect(product.get_absolute_url())

            messages.warning(request, _("The chosen combination of properties is not deliverable."))
            return HttpResponseRedirect(variant.get_absolute_url())

        return HttpResponseRedirect(variant.get_absolute_url())


def _calculate_property_price(request: HttpRequest) -> Decimal:
    """
    Calculates the price of the currently selected properties.
    """
    property_price = Decimal(0)
    for key, option_id in request.POST.items():
        if key.startswith("property"):
            try:
                property_group_id, property_id = map(int, key.split("-")[1:])
                prop = Property.objects.get(pk=property_id)
                if prop.is_select_field:
                    po = PropertyOption.objects.get(property=prop, pk=option_id)
                    if prop.add_price:
                        property_price += to_decimal(po.price)
            except (IndexError, ValueError, TypeError, PropertyOption.DoesNotExist, Property.DoesNotExist):
                pass
    return property_price
