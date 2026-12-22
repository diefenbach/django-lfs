import json
import sys
import urllib

from collections import deque
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from itertools import count

from typing import NotRequired, TypedDict

from django.conf import settings
from django.core.paginator import Page
from django.contrib.redirects.models import Redirect
from django.http import HttpRequest, HttpResponse
from django.utils import formats, timezone
from django.utils.functional import Promise
from django.utils.encoding import force_str

from babel.numbers import parse_decimal


def day_range(start: date | None, end: date | None) -> tuple[datetime | None, datetime | None]:
    """Turn the calendar days ``start`` and ``end`` of a date filter into aware datetimes in the shop's time zone.

    Returns the start of ``start`` and the start of the day after ``end``, so that ``>= start`` and ``< end``
    include both days completely. A missing day gives ``None``.
    """
    start_dt = timezone.make_aware(datetime.combine(start, time.min)) if start else None
    end_dt = timezone.make_aware(datetime.combine(end + timedelta(days=1), time.min)) if end else None
    return start_dt, end_dt


def is_ajax(request):
    """Returns True if request is an ajax request."""
    return request.META.get("HTTP_X_REQUESTED_WITH") == "XMLHttpRequest"


def l10n_float(string):
    """Takes a country specific decimal value as string and returns a float."""

    # TODO: Implement a proper transformation with babel or similar
    if settings.LANGUAGE_CODE == "de":
        string = string.replace(",", ".")

    try:
        return float(string)
    except ValueError:
        return 0.0


def atof(value: str) -> float:
    """
    Converts inputs like "6,6", "6.6", "1.234,56", etc., into floats in a language-sensitive manner.
    Language is based on settings.LANGUAGE_CODE.
    """
    return float(atodecimal(value))


def atodecimal(value: object) -> Decimal:
    """Read a number as typed, like ``atof``, but as a Decimal with every digit typed.

    The result can be ``NaN``, infinite, or too large for any field. Raises ``ValueError`` for text that is no number.
    """
    if not isinstance(value, str):
        value = str(value)

    language_code = (settings.LANGUAGE_CODE or "en").replace("-", "_")

    # This handles cases where a user mistakenly uses "." instead of "," as the decimal separator. With both, as in
    # "1.234,56", the point groups the thousands.
    if language_code == "de" and "." in value and "," not in value:
        value = value.replace(".", ",")

    return parse_decimal(value, locale=language_code)


def format_percent(value: float | int | Decimal) -> str:
    """Return the percentage ``value`` in the active language, without trailing zeros and with a no-break space
    before the sign: ``19 %``, ``5,5 %`` in German, ``5.5 %`` in English."""
    number = Decimal(str(value)).normalize()
    return f"{formats.number_format(number, use_l10n=True)}\xa0%"


def get_default_shop(request=None):
    """Returns the default shop."""
    from lfs.core.models import Shop

    if request:
        try:
            return request.shop
        except AttributeError:
            pass

    try:
        shop = Shop.objects.get(pk=1)
    except Shop.DoesNotExist:  # No guarantee that our shop will have pk=1 in postgres
        shop = Shop.objects.all()[0]

    if request:
        request.shop = shop

    return shop


def import_module(module):
    """Imports module with given dotted name."""
    try:
        module = sys.modules[module]
    except KeyError:
        __import__(module)
        module = sys.modules[module]
    return module


def import_symbol(symbol):
    """Imports symbol with given dotted name."""
    module_str, symbol_str = symbol.rsplit(".", 1)
    module = import_module(module_str)
    return getattr(module, symbol_str)


def render_to_ajax_response(html=None, message=None):
    """Encodes given html and message to JSON and returns a HTTP response."""
    if html is None:
        html = []
    result = json.dumps({"message": message, "html": html}, cls=LazyEncoder)

    return HttpResponse(result, content_type="application/json")


def get_current_categories(request, current_object):
    """Returns all current categories based on given request. Current
    categories are the current selected category and all parent categories of
    it.
    """
    if current_object and current_object.content_type == "category":
        parents = current_object.get_parents()
        current_categories = [current_object]
        current_categories.extend(parents)
    elif current_object and current_object.content_type == "product":
        current_categories = []
        category = current_object.get_current_category(request)
        while category:
            current_categories.append(category)
            category = category.parent
    else:
        current_categories = []

    return current_categories


def set_redirect_for(old_path, new_path):
    """Sets redirect path for the passed path."""
    try:
        redirect = Redirect.objects.get(site=settings.SITE_ID, old_path=old_path)
        redirect.new_path = new_path
        redirect.save()
    except Redirect.DoesNotExist:
        redirect = Redirect.objects.create(site_id=settings.SITE_ID, old_path=old_path, new_path=new_path)


def remove_redirect_for(path):
    """Removes the redirect path for given path."""
    try:
        redirect = Redirect.objects.get(old_path=path)
    except Redirect.DoesNotExist:
        return False
    else:
        redirect.delete()
        return True


def set_category_levels():
    """Sets the category levels based on the position in hierarchy."""
    from lfs.catalog.models import Category

    for category in Category.objects.all():
        category.level = len(category.get_parents()) + 1
        category.save()


def getLOL(objects, objects_per_row=3):
    """Returns a list of list of the passed objects with passed objects per
    row.
    """
    result = []
    row = []
    for i, obj in enumerate(objects):
        row.append(obj)
        if (i + 1) % objects_per_row == 0:
            result.append(row)
            row = []

    if len(row) > 0:
        result.append(row)

    return result


class LazyEncoder(json.JSONEncoder):
    """Encodes django's lazy i18n strings."""

    def default(self, obj):
        if isinstance(obj, Promise):
            return force_str(obj)
        return obj


class CategoryTree(object):
    """Represents a category tree."""

    def __init__(self, currents, start_level, expand_level):
        self.currents = currents
        self.start_level = start_level
        self.expand_level = expand_level

    def get_category_tree(self):
        """Returns a category tree"""
        from lfs.catalog.models import Category

        # NOTE: We don't use the level attribute of the category but calculate
        # actual position of a category based on the current tree. In this way
        # the category tree always start with level 1 (even if we start with
        # category level 2) an the correct css is applied.

        level = 0
        categories = []
        for category in Category.objects.filter(level=self.start_level):
            if category.exclude_from_navigation:
                continue

            if self.currents and category in self.currents:
                children = self._get_sub_tree(category, level + 1)
                is_current = True
            elif category.level <= self.expand_level:
                children = self._get_sub_tree(category, level + 1)
                is_current = False
            else:
                children = []
                is_current = False

            if self.start_level > 1:
                if category.parent in self.currents:
                    categories.append(
                        {
                            "category": category,
                            "children": children,
                            "level": level,
                            "is_current": is_current,
                        }
                    )
            else:
                categories.append(
                    {
                        "category": category,
                        "children": children,
                        "level": level,
                        "is_current": is_current,
                    }
                )

        return categories

    def _get_sub_tree(self, category, level):
        from lfs.catalog.models import Category

        categories = []
        for category in Category.objects.filter(parent=category):
            if category.exclude_from_navigation:
                continue

            if self.currents and category in self.currents:
                children = self._get_sub_tree(category, level + 1)
                is_current = True
            elif category.level <= self.expand_level:
                children = self._get_sub_tree(category, level + 1)
                is_current = False
            else:
                children = []
                is_current = False

            categories.append(
                {
                    "category": category,
                    "children": children,
                    "level": level,
                    "is_current": is_current,
                }
            )

        return categories


def define_page_range(current_page, total_pages, window=6):
    """Returns range of pages that contains current page and few pages before and after it.

    @current_page - starts from 1
    @tota_pages - total number of pages
    @window - maximum number of pages shown with current page - should be even

    Examples (cucumber style):
         Given window = 6
         When current_page is 8
         and total_pages = 20
         Then I should see: 5 6 7 [8] 9 10 11

         Given window = 6
         When current_page is 8
         and total_pages = 9
         Then I should see: 3 4 5 6 7 [8] 9

         Given window = 6
         When current_page is 1
         and total_pages = 9
         Then I should see: [1] 2 3 4 5 6 7
    """
    # maximum length of page range is window + 1
    maxlen = window + 1
    page_range = deque(maxlen=maxlen)

    # minimum possible index is either: (current_page - window) or 1
    window_start = (current_page - window) if (current_page - window) > 0 else 1

    # maximum possible index is current_page + window or total_pages
    window_end = total_pages if (current_page + window) > total_pages else (current_page + window)

    # if we have enough pages then we should end at preffered end
    preffered_end = current_page + int(window / 2.0)

    for i in count(window_start):
        if i > window_end:
            # if we're on first page then our window will be [1] 2 3 4 5 6 7
            break
        elif i > preffered_end and len(page_range) == maxlen:
            # if we have enough pages already then stop at preffered_end
            break
        page_range.append(i)
    return list(page_range)


def paginated_canonical_url(request, path, pagination):
    """Build the URL for the page selected by the paginator."""
    if pagination["current_page"] > 1:
        path += "?" + urllib.parse.urlencode({pagination["getparam"]: pagination["current_page"]})
    return request.build_absolute_uri(path)


# The request header of the theme's product list (product_list.js) when it fetches a further page of products; the
# views answer it with that page only (the category view with the list only).
PRODUCT_LIST_HEADER = "X-LFS-Product-List"

# How many pages a product list shows at most when it is opened at a later page (?start=N): the pages up to N.
MAX_LIST_PAGES = 5


def pages_up_to[T](current_page: Page[T], max_pages: int = MAX_LIST_PAGES) -> list[tuple[int, T]]:
    """The objects of the pages up to ``current_page``, each with the number of its page: of at most ``max_pages``
    pages, the last of them ``current_page``. A product list opened at page N shows the products before it too, so
    that it reads like the list the visitor scrolled through."""
    paginator = current_page.paginator
    first = max(1, current_page.number - max_pages + 1)
    objects = paginator.object_list[(first - 1) * paginator.per_page : current_page.end_index()]
    return [(first + i // paginator.per_page, obj) for i, obj in enumerate(objects)]


class Pagination(TypedDict):
    """The data of a page of a list for the templates (lfs_pagination): the page numbers around the current page,
    the links' parameter and the other GET parameters to keep, and the range of objects the page shows."""

    page_range: list[int]
    current_page: int
    total_pages: int
    has_next: bool
    has_prev: bool
    next: int
    prev: int
    url: str
    getparam: str
    first_page: int | None
    last_page: int | None
    getvars: str
    count: int
    per_page: int
    start_index: int
    end_index: int
    # Set by the views of product lists: the first page the list shows (it shows the pages before the current one
    # too), and the number of objects as text.
    range_start: NotRequired[int]
    total_text: NotRequired[str]


def lfs_pagination(request: HttpRequest, current_page: Page, url: str = "", getparam: str = "start") -> Pagination:
    """Return the pagination data of ``current_page`` for the templates: its links lead to ``url`` with the page
    number in the GET parameter ``getparam`` and keep the request's other GET parameters."""
    paginator = current_page.paginator
    current_page_no = current_page.number

    has_next = current_page.has_next()
    has_prev = current_page.has_previous()

    page_range = define_page_range(current_page.number, paginator.num_pages)

    first = 1
    last = paginator.num_pages

    if first in page_range:
        first = None

    if last in page_range:
        last = None

    to_return: Pagination = {
        "page_range": page_range,
        "current_page": current_page_no,
        "total_pages": paginator.num_pages,
        "has_next": has_next,
        "has_prev": has_prev,
        "next": current_page_no + 1,
        "prev": current_page_no - 1,
        "url": url,
        "getparam": getparam,
        "first_page": first,
        "last_page": last,
        "getvars": "",
        "count": paginator.count,
        "per_page": paginator.per_page,
        "start_index": current_page.start_index(),
        "end_index": current_page.end_index(),
    }

    getvars = request.GET.copy()
    if getparam in getvars:
        del getvars[getparam]
    if len(getvars.keys()) > 0:
        to_return["getvars"] = "&%s" % getvars.urlencode()
    return to_return
