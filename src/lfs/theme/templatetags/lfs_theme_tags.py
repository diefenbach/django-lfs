"""Template tags of the LFS default theme: navigation, footer, slots, optional add-ons, and mail footers."""

import html
import re
from collections.abc import Iterable
from typing import Any, TypedDict

from django.apps import apps
from django.conf import settings
from django.db.models import F, FloatField
from django.db.models.functions import Cast
from django.forms import boundfield
from django.template import Context, Library, Node, TemplateSyntaxError
from django.template.base import Parser, Token
from django.template.loader import get_template, render_to_string
from django.templatetags.static import static
from django.urls import reverse
from django.utils.html import format_html, strip_tags
from django.utils.safestring import SafeString, mark_safe
from django.utils.translation import get_language
from django.utils.translation import gettext as _

from crispy_forms.exceptions import CrispyError
from crispy_forms.utils import TEMPLATE_PACK

import lfs.cart.utils
import lfs.catalog.utils
import lfs.core.utils
import lfs.marketing.utils
import lfs.payment.utils
import lfs.shipping.utils
from lfs.catalog.models import Product, ProductPropertyValue, StaticBlock
from lfs.catalog.settings import PROPERTY_VALUE_TYPE_VARIANT, VARIANT
from lfs.theme.navigation import get_category_tree, get_path
from lfs.settings import lfs_setting

register = Library()


@register.simple_tag
def icon(name: str, css: str = "") -> SafeString:
    """Draw the theme's icon ``name``, a symbol of ``lfs_theme/img/icons.svg``, with the extra CSS classes ``css``.

    It takes the size and the colour of the text around it (_icons.scss) and is hidden from screen readers, so a link or
    button that shows only an icon needs an ``aria-label``.
    """
    return format_html(
        '<svg class="{}" aria-hidden="true"><use href="{}#{}"></use></svg>',
        f"icon icon-{name} {css}".rstrip(),
        static("lfs_theme/img/icons.svg"),
        name,
    )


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


@register.simple_tag(takes_context=True)
def support_chat_allowed(context: Context) -> bool:
    """Return whether the optional lfs_support_chat add-on is installed and the current user may use the chat.

    The add-on decides who may use it (``LFS_SUPPORT_CHAT_ALLOWED_USERS``), so widget and endpoint agree.
    """
    request = context.get("request")
    if request is None or not apps.is_installed("lfs_support_chat"):
        return False
    from lfs_support_chat.access import chat_allowed  # noqa: PLC0415 - optional add-on

    return chat_allowed(getattr(request, "user", None))


@register.simple_tag
def currency_code() -> str:
    """Return the shop's currency as ISO 4217 code (setting ``LFS_CURRENCY``), for structured data."""
    return lfs_setting("LFS_CURRENCY")


@register.simple_tag(takes_context=True)
def site_name(context: Context) -> str:
    """Return the shop's name, appended to page titles and given as og:site_name."""
    return lfs.core.utils.get_default_shop(context.get("request")).name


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


@register.simple_tag
def home_products(limit: int = 4) -> dict[str, object]:
    """The products of the start page: the featured products, or the top sellers when there are none.

    Returns ``{"title": ..., "products": [...]}`` with at most ``limit`` active products.
    """
    from lfs.marketing.models import FeaturedProduct

    featured = FeaturedProduct.objects.select_related("product__manufacturer").order_by("position")
    products = [entry.product for entry in featured if entry.product.is_active()][:limit]
    if products:
        return {"title": _("Featured products"), "products": products}
    return {"title": _("Top sellers"), "products": list(lfs.marketing.utils.get_topseller(limit))}


@register.simple_tag(takes_context=True)
def sale_products(context: Context, limit: int = 3) -> dict[str, object]:
    """The products with the highest discounts, for the sale band of the start page.

    Returns ``{"discount": ..., "products": [...]}``: at most ``limit`` active products, and the highest discount among
    them in whole percent.
    """
    on_sale = (
        Product.objects.filter(active=True, for_sale=True, price__gt=0, for_sale_price__lt=F("price"))
        .exclude(sub_type=VARIANT)
        .select_related("manufacturer")
        .order_by(Cast("for_sale_price", FloatField()) / Cast("price", FloatField()), "id")
    )
    # A product with variants shows its default variant, which may have no sale of its own: hence some in reserve.
    discounts = [(product, sale_discount(context, product)) for product in on_sale[: limit * 3]]
    shown = [(product, discount) for product, discount in discounts if discount][:limit]
    return {
        "discount": max((discount for _product, discount in shown), default=None),
        "products": [product for product, _discount in shown],
    }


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
    """Return the theme's colours for the HTML mails by name, e.g. ``{"primary": "#12332e", "tint": ...}``.

    They are read from the template lfs/mail/mail_colors.css, which ``npm run build:css`` generates from the theme's
    _colors.scss (see mail-colors.scss); mail clients need them written into inline styles. A shop theme brands its
    mails by overriding that template with its own build. Raises TemplateDoesNotExist if the file is missing."""
    css = get_template("lfs/mail/mail_colors.css").render()
    return dict(re.findall(r"--([\w-]+):\s*([^;}]+?)\s*[;}]", css))


@register.inclusion_tag("lfs/mail/mail_html_header.html", takes_context=True)
def email_html_header(context: Context) -> dict[str, Any]:
    """Render the HTML header of the shop's e-mails: the shop's name on the theme's tint."""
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
    """Draw ``score`` (0 to 5) as five stars, rounded to half stars.

    ``stars`` holds the name of each star's icon; ``score`` is passed on for the label that screen readers read out.
    """
    halves = round((score or 0) * 2)
    stars = ["star-fill" if halves >= 2 * i else "star-half" if halves == 2 * i - 1 else "star" for i in range(1, 6)]
    return {"stars": stars, "score": score or 0}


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
def display_product_name(product: Product) -> str:
    """Return the name of the product the product page shows: a product with variants shows its default variant."""
    return lfs.catalog.utils.get_display_product(None, product).get_name()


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


class CardRating(TypedDict):
    """Average score and number of active reviews of a product, for its card in product lists."""

    average: float | None
    amount: int


@register.simple_tag
def card_ratings() -> dict[int, CardRating]:
    """Return average score and number of active reviews of every reviewed product, by product id, for the cards of
    a product list: one query for the whole list instead of one per card."""
    from django.contrib.contenttypes.models import ContentType  # noqa: PLC0415
    from django.db.models import Avg, Count  # noqa: PLC0415
    from reviews.models import Review  # noqa: PLC0415

    rows = (
        Review.objects.filter(content_type=ContentType.objects.get_for_model(Product), active=True)
        .values("content_id")
        .annotate(average=Avg("score"), amount=Count("id"))
    )
    return {int(row["content_id"]): {"average": row["average"], "amount": row["amount"]} for row in rows}


@register.inclusion_tag("lfs_theme/card_rating.html")
def card_rating(product: Product, ratings: dict[int, CardRating]) -> CardRating:
    """Stars and review count of ``product`` on its card, from ``ratings`` (the ``card_ratings`` of the list);
    renders nothing when it has no active reviews."""
    return ratings.get(product.id, {"average": None, "amount": 0})


@register.filter
def differs_from(description: str | None, name: str | None) -> bool:
    """Return whether ``description`` (HTML) says more than ``name``: False when it is empty or, without tags,
    entities and extra whitespace, the same text as the name (ignoring case). Product cards then leave it out instead
    of repeating the name below it."""

    def plain(text: str | None) -> str:
        return " ".join(html.unescape(strip_tags(text or "")).split()).casefold()

    text = plain(description)
    return bool(text) and text != plain(name)


@register.simple_tag
def undeliverable_options(variant: Product) -> set[str]:
    """Return the variant select options that lead to a variant which is not deliverable, as
    "<group>|<property>|<option>".

    An option counts when the variant that has it, and the same values as ``variant`` in every other select, exists
    and is not deliverable. Options without such a variant are left alone: LFS picks the closest variant for them.
    """
    if not variant.is_variant():
        return set()
    values: dict[int, dict[tuple[int, int], str]] = {}
    for ppv in ProductPropertyValue.objects.filter(
        parent_id=variant.parent_id, product__active=True, type=PROPERTY_VALUE_TYPE_VARIANT
    ):
        values.setdefault(ppv.product_id, {})[(ppv.property_group_id or 0, ppv.property_id)] = ppv.value
    current = values.get(variant.id, {})
    variants = {v.id: v for v in Product.objects.filter(id__in=values)}
    result = set()
    for variant_id, own in values.items():
        differing = [key for key in own.keys() | current.keys() if own.get(key) != current.get(key)]
        if len(differing) == 1 and not variants[variant_id].is_deliverable():
            group_id, property_id = differing[0]
            result.add(f"{group_id}|{property_id}|{own.get(differing[0], '')}")
    return result


@register.simple_tag
def option_in(options: set[str], prop: dict[str, Any], option: dict[str, Any]) -> bool:
    """Return whether ``option`` of the select ``prop`` (dicts from ``Product.get_all_properties``) is in
    ``options``, the result of ``undeliverable_options``."""
    return f"{prop['property_group_id']}|{prop['id']}|{option['id']}" in options


@register.simple_tag(takes_context=True)
def sale_discount(context: Context, product: Product) -> int | None:
    """Return the sale discount of ``product`` in whole percent for its sale flag, or None when it is not on sale.

    A product with variants takes its default variant, as its card and page show that variant's prices.
    """
    shown = product.get_default_variant() if product.is_product_with_variants() else product
    if shown is None or not shown.get_for_sale():
        return None
    request = context.get("request")
    standard = shown.get_standard_price_gross(request)
    sale = shown.get_for_sale_price_gross(request)
    if not standard or sale >= standard:
        return None
    return round((standard - sale) / standard * 100)


@register.simple_tag
def shown_not_deliverable(product: Product) -> bool:
    """Return whether the product a card shows is not deliverable: for a product with variants its default variant,
    as the product page opens with that one."""
    shown = product.get_default_variant() if product.is_product_with_variants() else product
    return shown is not None and not shown.is_deliverable()


# Most product cards per row beside the portlet slots, per Bootstrap breakpoint (phones first): without portlets the
# content is the full width, with one slot 9/12 from xl, with both slots only 6/12 from xl.
_GRID_COLUMNS_WITHOUT_SLOTS = {"": 2, "lg": 3, "xl": 4}
_GRID_COLUMNS_WITH_ONE_SLOT = {"": 2, "xl": 3}
_GRID_COLUMNS_WITH_BOTH_SLOTS = {"": 2}


@register.simple_tag(takes_context=True)
def product_grid_class(context: Context, beside_portlets: bool = True, count: int | None = None) -> str:
    """Return the Bootstrap column classes of a card in a product grid.

    The number of cards per row depends on the portlet slots beside the grid (``SlotLeft``/``SlotRight`` from
    ``lfs_slots_information``) and the width of the screen: at most two between both slots. A page that does not
    show the portlet columns (the search) passes ``beside_portlets=False``. A grid of one short row (the start page)
    passes its number of cards as ``count``: it gets no more columns than cards, but always two, so a single card
    does not fill the width.
    """
    left = beside_portlets and bool(context.get("SlotLeft"))
    right = beside_portlets and bool(context.get("SlotRight"))
    if left and right:
        columns = _GRID_COLUMNS_WITH_BOTH_SLOTS
    elif left or right:
        columns = _GRID_COLUMNS_WITH_ONE_SLOT
    else:
        columns = _GRID_COLUMNS_WITHOUT_SLOTS
    classes = []
    previous = None
    for width, amount in columns.items():
        if count is not None:
            amount = min(amount, max(count, 2))
        if amount != previous:
            classes.append(f"col-{width}-{12 // amount}" if width else f"col-{12 // amount}")
            previous = amount
    return " ".join(classes)
