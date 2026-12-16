"""Template tags and filters of the management.

The formats of values live here, so that every list, sidebar and detail page shows a value the same way: load
``lfs_manage_tags`` and use ``short_datetime``, ``short_date``, ``currency``, ``percent``, ``quantity``, ``or_dash``,
``active_badge`` and ``order_state``.
"""

import datetime
from decimal import Decimal

from django import template
from django.template.base import FilterExpression, token_kwargs
from django.template.defaultfilters import date as date_filter
from django.utils.formats import get_format
from django.utils.safestring import mark_safe
from django.template.loader import render_to_string
from django.utils.html import format_html
from django.utils.safestring import SafeString
from django.utils.translation import gettext
from django.utils.translation import pgettext, pgettext_lazy

from lfs.catalog.models import Category
from lfs.core.templatetags.lfs_tags import currency, quantity
from lfs.core.utils import format_percent
from lfs.manage.order_states import order_state_name
from lfs.manage.utils import EMPTY
from lfs.manufacturer.models import Manufacturer
from lfs.manage.menu import MenuGroup, menu

register = template.Library()

# Money and quantities, registered here too so that the formats of the management are in one library.
register.filter("currency", currency)
register.filter("quantity", quantity)


def _is_empty(value: object) -> bool:
    return value is None or value == ""


@register.filter(expects_localtime=True)
def short_datetime(value: datetime.datetime | None) -> str:
    """Date and time in the active language's ``SHORT_DATETIME_FORMAT`` and the shop's time zone (``14.12.2026
    08:50``), without weekday; ``–`` without a value."""
    return EMPTY if _is_empty(value) else date_filter(value, "SHORT_DATETIME_FORMAT")


@register.filter(expects_localtime=True)
def short_date(value: datetime.date | None) -> str:
    """A date without time in the active language's ``SHORT_DATE_FORMAT`` (``14.12.2026``); ``–`` without a
    value."""
    return EMPTY if _is_empty(value) else date_filter(value, "SHORT_DATE_FORMAT")


@register.filter
def percent(value: float | int | Decimal | None) -> str:
    """A percentage in the active language without trailing zeros (``19 %``, ``5,5 %``); ``–`` without a value."""
    return EMPTY if _is_empty(value) else format_percent(value)  # type: ignore[arg-type]


@register.filter
def or_dash(value: object) -> object:
    """The value, or ``–`` when it is empty (None or an empty string; 0 is a value)."""
    return EMPTY if _is_empty(value) or (isinstance(value, str) and not value.strip()) else value


@register.filter
def active_badge(active: bool) -> SafeString:
    """The active state as a badge: "Active" in green or "Inactive" in grey."""
    if active:
        return format_html('<span class="badge text-bg-success">{}</span>', pgettext("manage", "Active"))
    return format_html('<span class="badge text-bg-secondary">{}</span>', pgettext("manage", "Inactive"))


@register.filter
def order_state(state: int) -> str:
    """The management's name of an order state (``Order.get_state_display`` is the shop's)."""
    return order_state_name(state)


# Django writes its formats with Python's strftime codes (%d.%m.%Y), flatpickr with its own tokens (d.m.Y; minutes are
# "i"). These are the codes in the first input formats of all Django locales.
PICKER_TOKENS = {"%d": "d", "%m": "m", "%Y": "Y", "%H": "H", "%M": "i", "%S": "S"}

# Labels of the tabs whose views pass only a key, with the context "tab" ("View" is a noun here, not "to view").
# Product tabs carry their own label (lfs.manage.products.tabs).
TAB_LABELS = {
    "carousel": pgettext_lazy("tab", "Carousel"),
    "data": pgettext_lazy("tab", "Data"),
    "default_values": pgettext_lazy("tab", "Default Values"),
    "list": pgettext_lazy("tab", "List"),
    "order_numbers": pgettext_lazy("tab", "Order Numbers"),
    "portlets": pgettext_lazy("tab", "Portlets"),
    "products": pgettext_lazy("tab", "Products"),
    "properties": pgettext_lazy("tab", "Properties"),
    "property_groups": pgettext_lazy("tab", "Property Groups"),
    "seo": pgettext_lazy("tab", "SEO"),
    "units": pgettext_lazy("tab", "Units"),
    "upload": pgettext_lazy("tab", "Upload"),
    "view": pgettext_lazy("tab", "View"),
}


@register.filter
def tab_label(key: str) -> str:
    """Return the translated label of the tab ``key``; an unknown key is capitalised and translated if possible."""
    label = TAB_LABELS.get(key)
    return str(label) if label is not None else gettext(key.replace("_", " ").capitalize())


@register.inclusion_tag("manage/category/category_filter.html", takes_context=True)
def category_filter(context, css_class="", name="category"):
    """Returns the categories of the shop for management purposes.

    The css_class attribute is used for different ajax based requests in
    different views.
    """
    request = context.get("request")
    selected = request.session.get("product_filters", {}).get("category")
    categories = []
    for category in Category.objects.filter(parent=None):
        children = category_filter_children(request, category, name)
        categories.append(
            {
                "id": category.id,
                "name": category.name,
                "children": children,
                "selected": str(category.id) == selected,
            }
        )

    result = {"categories": categories, "css_class": css_class, "name": name, "selected": selected}
    return result


# NOTE: The reason why not to use another inclusion_tag is that the request is
# not available within an inclusion_tag if one inclusion_tag is called by
# another. (Don't know why yet.)
def category_filter_children(request, category, name="category_filter", level=1):
    """Returns the children of the given category as HTML."""
    categories = []
    for category in category.category_set.all():
        children = category_filter_children(request, category, name, level + 1)
        categories.append(
            {
                "id": category.id,
                "name": "%s%s" % ("&nbsp;" * level * 5, category.name),
                "children": children,
                "level": level,
                "selected": str(category.id) == request.session.get("product_filters", {}).get("category"),
            }
        )

    result = render_to_string(
        "manage/category/category_filter_children.html", request=request, context={"categories": categories}
    )

    return result


@register.inclusion_tag("manage/manufacturers/manufacturer_filter.html", takes_context=True)
def manufacturer_filter(context, css_class="", name="manufacturer"):
    """Returns the categories of the shop for management purposes.

    The css_class attribute is used for different ajax based requests in
    different views.
    """
    request = context.get("request")
    selected = request.session.get("product_filters", {}).get("manufacturer")
    manufacturers = []
    for manufacturer in Manufacturer.objects.all():
        manufacturers.append(
            {
                "id": manufacturer.id,
                "name": manufacturer.name,
                "selected": str(manufacturer.id) == selected,
            }
        )

    result = {"manufacturers": manufacturers, "css_class": css_class, "name": name, "selected": selected}
    return result


@register.simple_tag
def picker_format(name: str) -> str:
    """Return the first of Django's input formats ``name`` (e.g. ``DATE_INPUT_FORMATS``) of the active language in
    flatpickr's tokens.

    Form fields render dates in that format and read it back, so the date picker writes it too.
    """
    result = get_format(name)[0]
    for code, token in PICKER_TOKENS.items():
        result = result.replace(code, token)
    return result


@register.simple_tag
def manage_menu() -> list[MenuGroup]:
    """Return the groups of the management's main menu (lfs.manage.menu) for base.html."""
    return menu()


# The arguments the page header takes (manage/snippets/page_header.html describes them).
PAGE_HEADER_ARGUMENTS = (
    "section",
    "section_url",
    "title",
    "count",
    "add_url",
    "add_label",
    "delete_url",
    "delete_label",
    "view_url",
    "preview_url",
)


class PageHeaderNode(template.Node):
    """Renders manage/snippets/page_header.html with the tag's arguments; what stands between the tags is rendered as
    further header actions, after adding and before deleting."""

    def __init__(self, nodelist: template.NodeList, arguments: dict[str, FilterExpression]) -> None:
        self.nodelist = nodelist
        self.arguments = arguments

    def render(self, context: template.Context) -> str:
        values = {name: value.resolve(context) for name, value in self.arguments.items()}
        values["more_actions"] = mark_safe(self.nodelist.render(context).strip())  # noqa: S308 (rendered template)
        header = context.template.engine.get_template("manage/snippets/page_header.html")
        with context.push(**values):
            return header.render(context)


@register.tag
def page_header(parser: template.base.Parser, token: template.base.Token) -> PageHeaderNode:
    """The header of a management page: the breadcrumb as the page's heading and the header actions.

    Usage::

        {% translate "Pages" context "manage" as section %}
        {% page_header section=section title=page.title add_url=... add_label=... delete_url=... %}
            <button type="button" class="btn btn-sm btn-outline-primary" hx-get="...">...</button>
        {% endpage_header %}

    Raises TemplateSyntaxError for an argument the header does not know or one without a name.
    """
    bits = token.split_contents()
    arguments = token_kwargs(bits[1:], parser)
    if len(arguments) != len(bits) - 1:
        raise template.TemplateSyntaxError(f"'{bits[0]}' takes only named arguments")
    unknown = set(arguments) - set(PAGE_HEADER_ARGUMENTS)
    if unknown:
        raise template.TemplateSyntaxError(f"'{bits[0]}' does not know {', '.join(sorted(unknown))}")
    nodelist = parser.parse(("endpage_header",))
    parser.delete_first_token()
    return PageHeaderNode(nodelist, arguments)
