"""Template tags of the LFS default theme: navigation, footer, slots, optional add-ons, and mail footers."""

import re
from collections.abc import Iterable
from typing import Any, TypedDict

from django.apps import apps
from django.conf import settings
from django.forms import boundfield
from django.template import Context, Library, Node, TemplateSyntaxError
from django.template.base import Parser, Token
from django.template.loader import get_template, render_to_string
from django.urls import reverse
from django.utils.safestring import SafeString, mark_safe
from django.utils.translation import get_language

from crispy_forms.exceptions import CrispyError
from crispy_forms.utils import TEMPLATE_PACK

import lfs.catalog.utils
import lfs.core.utils
import lfs.marketing.utils
from lfs.catalog.models import Product, StaticBlock
from lfs.theme.navigation import get_category_tree, get_path

register = Library()


@register.simple_tag(takes_context=True)
def addon_include(context: Context, app_label: str, template_name: str) -> SafeString:
    """Render ``template_name`` with the current context only when the add-on ``app_label`` is installed.

    The theme supports optional add-ons (bulk prices, samples, carousel, Google Tag Manager, ...). Their template tags
    can only be loaded when they are installed, so the parts that use them live in their own templates under
    ``lfs_theme/addons/``, which this tag renders only for installed add-ons.
    """
    if not apps.is_installed(app_label):
        return mark_safe("")
    return mark_safe(render_to_string(template_name, context.flatten(), request=context.get("request")))  # noqa: S308 - a rendered (escaped) template


@register.simple_tag
def addon_installed(app_label: str) -> bool:
    """Return whether the add-on ``app_label`` is installed, for markup that only an add-on's JavaScript uses."""
    return apps.is_installed(app_label)


@register.simple_tag
def currency_code() -> str:
    """Return the shop's currency as ISO 4217 code (setting ``LFS_CURRENCY``), for structured data."""
    return getattr(settings, "LFS_CURRENCY", "EUR")


@register.simple_tag(takes_context=True)
def site_name(context: Context) -> str:
    """Return the shop's name, appended to page titles and given as og:site_name."""
    return lfs.core.utils.get_default_shop(context.get("request")).name


@register.inclusion_tag("lfs_theme/categories_footer.html")
def categories_footer() -> dict[str, Any]:
    """Display the top-level categories and their children in the footer."""
    return {"categories": get_category_tree()["categories"]}


class FooterNode(Node):
    """Put the first three static blocks into the context as ``footer``, for the footer columns."""

    def render(self, context: Context) -> str:
        """Set ``footer`` in the context; renders nothing."""
        context["footer"] = StaticBlock.objects.all()[:3]
        return ""


@register.tag("footer")
def do_footer(parser: Parser, token: Token) -> FooterNode:
    """Put the first three static blocks into the context as ``footer``."""
    bits = token.split_contents()
    if len(bits) != 1:
        raise TemplateSyntaxError(f"{bits[0]} tag needs no arguments")
    return FooterNode()


class TopsellerNode(Node):
    """Put the top sellers into the context as ``topseller``, in rows of five.

    On a product or category page the top sellers of that category, otherwise those of the whole shop.
    """

    def render(self, context: Context) -> str:
        """Set ``topseller`` in the context; renders nothing."""
        obj = context.get("category") or context.get("product")
        if obj is None:
            topseller = lfs.marketing.utils.get_topseller()
        elif isinstance(obj, Product):
            category = lfs.catalog.utils.get_current_product_category(context.get("request"), obj)
            topseller = lfs.marketing.utils.get_topseller_for_category(category, 5)
        else:
            topseller = lfs.marketing.utils.get_topseller_for_category(obj, 5)
        context["topseller"] = lfs.core.utils.getLOL(topseller, 5)
        return ""


@register.tag("topseller")
def do_topseller(parser: Parser, token: Token) -> TopsellerNode:
    """Put the top sellers into the context as ``topseller``."""
    bits = token.split_contents()
    if len(bits) != 1:
        raise TemplateSyntaxError(f"{bits[0]} tag needs no arguments")
    return TopsellerNode()


@register.inclusion_tag("lfs_theme/top_nav.html", takes_context=True)
def top_nav(context: Context) -> dict[str, Any]:
    """Build the desktop menu and the drawer of the mobile menu from the cached category tree.

    The categories on the path to the current one (the page's category, or the product's) are marked as current.
    The drawer names the URL its levels are loaded from, and the current category, which main.js opens.
    """
    request = context.get("request")
    tree = get_category_tree()
    current = context.get("category")
    if current is None and context.get("product") is not None:
        current = context["product"].get_current_category(request)
    path = get_path(tree["categories"], current.id if current else None)

    mobile_menu_url = f"{reverse('lfs_theme_mobile_menu')}?v={tree['version']}-{get_language()}"

    return {
        "categories": tree["categories"],
        "current_ids": {category["id"] for category in path},
        "current_url": path[-1]["url"] if path else "",
        "mobile_menu_url": mobile_menu_url,
    }


@register.filter(name="as_crispy_field_no_label")
def as_crispy_field_no_label(
    field: boundfield.BoundField, template_pack: str = TEMPLATE_PACK, label_class: str = "", field_class: str = ""
) -> SafeString:
    """Render a form field like crispy-forms' ``as_crispy_field``, but without its label."""
    if not isinstance(field, boundfield.BoundField) and settings.DEBUG:
        raise CrispyError("|as_crispy_field_no_label got passed an invalid or inexistent field")

    attributes = {
        "field": field,
        "form_show_errors": True,
        "form_show_labels": False,
        "label_class": label_class,
        "field_class": field_class,
    }
    helper = getattr(field.form, "helper", None)
    template_path = None
    if helper is not None:
        attributes.update(helper.get_attributes(template_pack))
        template_path = helper.field_template
    template = get_template(template_path or f"{template_pack}/field.html")
    return template.render(attributes)


@register.simple_tag
def mail_colors() -> dict[str, str]:
    """Return the theme's colours for the HTML mails by name, e.g. ``{"primary": "#8a5a00", "sand": ...}``.

    They are read from the template lfs/mail/mail_colors.css, which ``npm run build:css`` generates from the theme's
    _colors.scss (see mail-colors.scss); mail clients need them written into inline styles. A shop theme brands its
    mails by overriding that template with its own build. Raises TemplateDoesNotExist if the file is missing."""
    css = get_template("lfs/mail/mail_colors.css").render()
    return dict(re.findall(r"--([\w-]+):\s*([^;}]+?)\s*[;}]", css))


@register.inclusion_tag("lfs/mail/mail_html_header.html", takes_context=True)
def email_html_header(context: Context) -> dict[str, Any]:
    """Render the HTML header of the shop's e-mails: the shop's name on the theme's sand colour."""
    return {"shop": lfs.core.utils.get_default_shop(context.get("request")), "colors": mail_colors()}


@register.inclusion_tag("lfs/mail/mail_html_footer.html", takes_context=True)
def email_html_footer(context: Context) -> dict[str, Any]:
    """Render the HTML footer of the shop's e-mails."""
    return {"shop": lfs.core.utils.get_default_shop(context.get("request")), "colors": mail_colors()}


@register.inclusion_tag("lfs/mail/mail_text_footer.html", takes_context=True)
def email_text_footer(context: Context) -> dict[str, Any]:
    """Render the plain-text footer of the shop's e-mails."""
    return {"shop": lfs.core.utils.get_default_shop(context.get("request"))}


@register.filter
def cart_delivery_time(cart: Any, request: Any) -> Any:
    """Return the longest delivery time of the cart's products, for the checkout summary; None without a cart."""
    return cart.get_delivery_time(request) if cart else None


@register.inclusion_tag("lfs_theme/star_rating.html")
def star_rating(score: float | None) -> dict[str, Any]:
    """Draw ``score`` (0 to 5) as five Bootstrap Icons stars, rounded to half stars.

    Each star is "fill", "half", or "empty"; ``score`` is passed on for the label that screen readers read out.
    """
    halves = round((score or 0) * 2)
    kinds = ["fill" if halves >= 2 * i else "half" if halves == 2 * i - 1 else "empty" for i in range(1, 6)]
    return {"stars": kinds, "score": score or 0}


class ReviewSummary(TypedDict):
    """Average score and number of a product's reviews."""

    average: float | None
    count: int


@register.simple_tag
def review_summary(reviews: Iterable[Any]) -> ReviewSummary:
    """Return the average score (None without reviews) and the number of ``reviews``, the active reviews that
    ``reviews_for_instance`` passes to its template."""
    scores = [review.score for review in reviews]
    return {"average": sum(scores) / len(scores) if scores else None, "count": len(scores)}


class VariantRow(TypedDict):
    """A variant with the (title, value) pairs that tell it apart from the other variants, and its own name, which is
    empty when it is its parent's."""

    variant: Product
    values: list[tuple[str, str]]
    name: str


class VariantList(TypedDict):
    """The variant list of a product page: column titles, one row per variant, and the properties all share."""

    titles: list[str]
    rows: list[VariantRow]
    shared: list[tuple[str, str]]


def _own_name(variant: Product) -> str:
    """Return the name of ``variant`` when it differs from its parent's, else an empty string."""
    name = variant.get_name()
    return name if variant.parent is None or name != variant.parent.get_name() else ""


@register.simple_tag
def variant_list(variants: list[Product]) -> VariantList:
    """Split the properties of ``variants`` into those that tell them apart, one column each, and those that all
    variants share, which the list shows once. A variant's own name is no column, since mostly every variant has the
    name of its product; the row carries it only where it differs from the parent's, as a line below the values.

    Takes the variants as ``Product.get_variants`` returns them, which know their parent without a query of their own.
    """
    properties = [[(p["title"], p["value"]) for p in variant.get_variant_properties()] for variant in variants]
    columns: list[list[tuple[str, str]]] = [[] for _variant in variants]
    shared: list[tuple[str, str]] = []
    titles = [title for title, _value in properties[0]] if properties else []
    for index, title in enumerate(titles):
        values = [props[index][1] if index < len(props) else "" for props in properties]
        if len(set(values)) == 1:
            shared.append((title, values[0]))
        else:
            for column, value in zip(columns, values):
                column.append((title, value))
    return {
        "titles": [title for title, _value in columns[0]] if columns else [],
        "rows": [
            {"variant": variant, "values": values, "name": _own_name(variant)}
            for variant, values in zip(variants, columns)
        ],
        "shared": shared,
    }


@register.simple_tag
def active_filter_count(
    price_filters: dict | list | None, product_filters: dict | None, manufacturer_filters: dict | list | None
) -> int:
    """Return how many filters of the filter portlet are set: the price range, each checked option, each number
    range and each manufacturer count one.

    Takes the filters as LFS' filter portlet passes them to its template (``lfs.catalog.utils.get_*_filters``), which
    give ``[]`` or ``None`` when a filter is switched off or has nothing to offer.
    """
    count = 1 if price_filters and price_filters["show_reset"] else 0
    if product_filters:
        for group in product_filters["select_fields"]:
            for prop in group["properties"]:
                count += sum(1 for option in prop["items"] if option.get("checked"))
        for group in product_filters["number_fields"]:
            count += sum(1 for prop in group["items"] if prop["show_reset"])
    if manufacturer_filters:
        count += sum(1 for item in manufacturer_filters["items"] if item["selected"])
    return count


@register.simple_tag(takes_context=True)
def prices_include_tax(context: Context, products: Iterable[Product]) -> set[bool]:
    """Return whether the prices of ``products`` include VAT: ``{True}``, ``{False}``, or both when the products have
    price calculators that differ in it. A product portlet shows its VAT note once below its rows, and both notes
    when the products differ, so the note is right for every product.
    """
    request = context.get("request")
    return {product.price_includes_tax(request) for product in products}


# Spacing an HTML editor leaves in content: blanks (also as entities), line breaks, and inline tags a block starts with.
_BLANK = r"(?:\s|&nbsp;|&#160;|&#xa0;|\xa0)"
_BLANK_OR_BR = rf"(?:{_BLANK}|<br\s*/?>)"
_BLOCK = r"(?:p|div|ul|ol|li|h[1-6]|blockquote|table)"
_EMPTY_PARAGRAPH = re.compile(rf"<p\b[^>]*>{_BLANK_OR_BR}*</p>", re.IGNORECASE)
_BLANKS_AFTER_BLOCK_START = re.compile(
    rf"(\A|<{_BLOCK}\b[^>]*>|</{_BLOCK}>)((?:\s*<(?:strong|b|em|i|span|a)\b[^>]*>)*){_BLANK_OR_BR}+", re.IGNORECASE
)
_BLANKS_BEFORE_BLOCK_END = re.compile(rf"{_BLANK_OR_BR}+(?=</?{_BLOCK}\b|\Z)", re.IGNORECASE)


@register.filter(is_safe=True)
def tidy_editor_html(html: str | None) -> str:
    """Remove the spacing an HTML editor leaves in content, so the theme's CSS spaces it alone.

    Drops empty paragraphs (also those holding only `&nbsp;` or `<br>`, which CSS cannot hide) and blanks and line
    breaks at the start and end of the content and of its blocks. Line breaks within text stay. The result is only as
    safe as the content: HTML marked safe (`|safe`) stays HTML, anything else is escaped by the template.
    """
    previous = None
    html = html or ""
    while html != previous:
        previous = html
        html = _EMPTY_PARAGRAPH.sub("", html)
        html = _BLANKS_AFTER_BLOCK_START.sub(r"\1\2", html)
        html = _BLANKS_BEFORE_BLOCK_END.sub("", html)
    return html.strip()


# Units that just count pieces; a price "per piece" says nothing the buyer does not assume, so short rows leave it out.
PIECE_UNITS = {"stück", "stk", "stk.", "pcs", "pcs.", "piece", "pieces"}


@register.filter
def unless_piece(unit: str) -> str:
    """Return the price unit, or "" when it only counts pieces (Stück, pcs., ...)."""
    return "" if (unit or "").strip().lower() in PIECE_UNITS else unit


@register.filter
def discount_percent(price: float, standard_price: float) -> int:
    """Return how many whole percent ``price`` lies below ``standard_price``; 0 when it is not lower."""
    if not standard_price or not price or price >= standard_price:
        return 0
    return round((1 - price / standard_price) * 100)
