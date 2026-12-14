import math
import logging

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP


from django import template
from django.conf import settings
from django.core.cache import cache
from django.urls import reverse
from django.utils import formats
from django.forms import BoundField
from django.http import HttpRequest
from django.template import Node, TemplateSyntaxError
from django.utils.safestring import mark_safe
from django.utils.translation import gettext_lazy as _

import lfs.catalog.utils
import lfs.core.utils
from lfs.catalog.models import Category
from lfs.catalog.settings import CATEGORY_VARIANT_CHEAPEST_PRICES
from lfs.catalog.settings import SORTING_MAP
from lfs.theme.navigation import NavCategory, get_category_tree
from lfs.catalog.models import Product
from lfs.core.models import Action
from lfs.core.money import round_money, to_decimal, to_quantity
from lfs.manufacturer.models import Manufacturer
from lfs.order.models import Order
from lfs.page.models import Page
from lfs.shipping import utils as shipping_utils
from lfs.settings import lfs_setting

logger = logging.getLogger(__name__)
register = template.Library()


@register.filter
def replace_comma(value):
    """Replaces commas with periods in a string."""
    return str(value).replace(",", ".")


class IfLocalNode(template.Node):
    def __init__(self, nodelist):
        self.nodelist = nodelist

    def render(self, context):
        if lfs_setting("LFS_IS_LOCAL"):
            return self.nodelist.render(context)
        return ""


@register.tag(name="if_local")
def do_if_local(parser, token):
    """
    Custom template tag {% if_local %} ... {% endif_local %}
    Checks if settings.IS_LOCAL is True.
    """
    nodelist = parser.parse(("endif_local",))
    parser.delete_first_token()

    return IfLocalNode(nodelist)


@register.inclusion_tag("lfs/catalog/category_tree.html", takes_context=True)
def category_tree(context):
    request = context.get("request")
    current_object = context.get("current_object")
    currents = lfs.core.utils.get_current_categories(request, current_object)

    ct = lfs.core.utils.CategoryTree(currents=currents, start_level=1, expand_level=100)
    return {
        "category_tree": ct.get_category_tree(),
        "request": request,
    }


@register.simple_tag
def top_categories() -> list[NavCategory]:
    """The top-level categories of the shop's menu, in their order, for a theme's own markup (e.g. category tiles).

    They come from the cached category tree of the navigation (``lfs.theme.navigation``), so the tag needs no query
    once the tree is cached and leaves out what the menu leaves out (categories excluded from the navigation). Each
    entry has ``id``, ``name``, ``url``, ``image`` (URL of the 60x60 thumbnail, or None) and ``children``.
    """
    return get_category_tree()["categories"]


@register.inclusion_tag("lfs/catalog/category_tree_children.html", takes_context=True)
def category_tree_children(context, category):
    request = context.get("request")
    if category["category"].get_absolute_url() == request.path:
        is_current = True
    else:
        is_current = False

    return {
        "category": category["category"],
        "categories": category["children"],
        "is_current": is_current,
        "request": request,
    }


@register.inclusion_tag("lfs/portlets/category_children.html", takes_context=True)
def category_children(context, categories):
    """ """
    return {"categories": categories}


@register.inclusion_tag("lfs/shop/google_analytics_tracking.html", takes_context=True)
def google_analytics_tracking(context):
    """Returns google analytics tracking code which has been entered to the
    shop.
    """
    shop = lfs.core.utils.get_default_shop(context.get("request"))
    return {
        "ga_site_tracking": shop.ga_site_tracking,
        "google_analytics_id": shop.google_analytics_id,
    }


@register.inclusion_tag("lfs/shop/google_analytics_ecommerce.html", takes_context=True)
def google_analytics_ecommerce(context, clear_session=True):
    """Returns google analytics e-commerce tracking code. This should be
    displayed on the thank-you page.
    """
    request = context.get("request")
    order = Order.objects.filter(pk=request.session.get("order")).first()
    shop = lfs.core.utils.get_default_shop(request)

    # The order is removed from the session. It has been added after the order
    # has been payed within the checkout process. See order.utils for more.
    if clear_session and "order" in request.session:
        del request.session["order"]

    if "voucher" in request.session:
        del request.session["voucher"]

    return {
        "request": request,
        "order": order,
        "shop": shop,
        "ga_ecommerce_tracking": shop.ga_ecommerce_tracking,
        "google_analytics_id": shop.google_analytics_id,
    }


def _get_shipping(context, product):
    request = context.get("request")
    if product.is_deliverable() is False:
        return {"deliverable": False, "delivery_time": shipping_utils.get_product_delivery_time(request, product)}
    else:
        return {"deliverable": True, "delivery_time": shipping_utils.get_product_delivery_time(request, product)}


@register.inclusion_tag("lfs/shipping/shipping_tag.html", takes_context=True)
def shipping(context, variant):
    return _get_shipping(context, variant)


@register.inclusion_tag("lfs/catalog/sorting.html", takes_context=True)
def sorting(context, relevance: bool = False) -> dict:
    """The sorting select: the sortings of ``SORTING_MAP`` and the customer's current one.

    With ``relevance`` (the search) it offers "Relevance" first, selected while the customer has chosen no sorting;
    choosing it removes the customer's sorting.
    """
    request = context.get("request")
    sorting = request.session.get("sorting")
    # prepare list of available sort options, sorted by SORTING_MAP_ORDER
    sort_options = []
    for item in SORTING_MAP:
        sort_options.append(item)
    return {"current": sorting, "sort_options": sort_options, "relevance": relevance}


@register.inclusion_tag("lfs/catalog/breadcrumbs.html", takes_context=True)
def breadcrumbs(context, obj, current_page=""):
    """Returns the breadcrumbs for a category, product, page, manufacturer or plain text.

    For a category or a product ``current_page`` (e.g. "Add Review") is added as the last entry. The chain of a
    category is cached by its slug without the current page.
    """
    current = [{"name": current_page}] if current_page else []
    if isinstance(obj, Category):
        cache_key = "%s-category-breadcrumbs-%s" % (settings.CACHE_MIDDLEWARE_KEY_PREFIX, obj.slug)
        cached = cache.get(cache_key)
        if cached is None:
            objects = []
            while obj is not None:
                objects.insert(
                    0,
                    {
                        "name": obj.name,
                        "url": obj.get_absolute_url(),
                    },
                )
                obj = obj.parent
            cached = {"objects": objects}
            cache.set(cache_key, cached)

        result = {
            "objects": list(cached["objects"]) + current,
        }
    elif isinstance(obj, Product):
        request = context.get("request")
        objects = [
            {
                "name": obj.get_name(),
                "url": obj.get_absolute_url(),
            }
        ]
        # product page may be visited from manufacturer or category
        lm_id = request.session.get("last_manufacturer")
        lm = Manufacturer.objects.filter(id=lm_id).first()

        if lm and obj.manufacturer == lm:
            objects.insert(
                0,
                {
                    "name": lm.name,
                    "url": lm.get_absolute_url(),
                },
            )
            objects.insert(0, {"name": _("Manufacturers"), "url": reverse("lfs_manufacturers")})
        else:
            category = obj.get_current_category(request)
            if category:
                while category is not None:
                    objects.insert(
                        0,
                        {
                            "name": category.name,
                            "url": category.get_absolute_url(),
                        },
                    )
                    category = category.parent

        result = {
            "objects": objects + current,
        }
    elif isinstance(obj, Page):
        objects = []
        objects.append({"name": _("Information"), "url": reverse("lfs_pages")})
        objects.append({"name": obj.title})

        result = {
            "objects": objects,
        }
    elif isinstance(obj, Manufacturer):
        objects = []
        objects.append({"name": _("Manufacturers"), "url": reverse("lfs_manufacturers")})
        objects.append({"name": obj.name})

        result = {
            "objects": objects,
        }
    else:
        result = {
            "objects": ({"name": obj},),
        }

    result["request"] = context.get("request")
    return result


class ActionsNode(Node):
    """
    Node for do_actions.
    """

    def __init__(self, group_name):
        self.group_name = group_name

    def render(self, context):
        context["actions"] = Action.objects.filter(active=True, group__name=self.group_name)
        return ""


@register.tag("actions")
def do_actions(parser, token):
    """
    Returns the actions for the group with the given id.
    """
    bits = token.contents.split()
    len_bits = len(bits)
    if len_bits != 2:
        raise TemplateSyntaxError(_("%s tag needs group id as argument") % bits[0])
    return ActionsNode(bits[1])


def _link_matches_path(link: str, path: str) -> bool:
    """Return whether a tab with ``link`` belongs to the page at ``path``: the same page or one below it.

    "/" belongs only to the home page; "/page" belongs to "/page/imprint" but not to "/pages-archive".
    """
    return path == link or (link != "/" and path.startswith(link.rstrip("/") + "/"))


@register.inclusion_tag("lfs/shop/tabs.html", takes_context=True)
def tabs(context, obj=None):
    """ """
    if obj is None:
        obj = context.get("product") or context.get("category")

    request = context.get("request")
    tabs = Action.objects.filter(active=True, group=1)
    if isinstance(obj, (Product, Category)):
        top_category = lfs.catalog.utils.get_current_top_category(request, obj)
        if top_category:
            for tab in tabs:
                if _link_matches_path(tab.link, top_category.get_absolute_url()):
                    tab.selected = True
                    break
    else:
        for tab in tabs:
            if _link_matches_path(tab.link, request.path):
                tab.selected = True
                break

    return {
        "tabs": tabs,
    }


# TODO: Move this to shop utils or similar
@register.filter
def currency(value: object, request: HttpRequest | None = None, grouping: bool = True) -> str:
    """
    Returns the formatted currency string based on LFS settings.

    Args:
        value (Decimal | float): The amount; rounded half up to cents, a float first without its noise (as
            ``lfs.core.money.round_money`` does), anything that is no number shown as zero.
        request (HttpRequest, optional): The HTTP request object. Defaults to None.
        grouping (bool, optional): Whether to group thousands in the format of the active language (``1.021,96`` in
            German, ``1,021.96`` in English), whatever ``USE_THOUSAND_SEPARATOR`` says. Defaults to True.

    Returns:
        str: The formatted currency string with the currency symbol and value.
    """
    try:
        rounded_num = round_money(value)
    except (InvalidOperation, TypeError, ValueError):
        # No price (None) or no number: shown as zero, formatted like any other price.
        rounded_num = Decimal("0.00")

    currency = lfs_setting("LFS_CURRENCY")
    price = formats.number_format(rounded_num, decimal_pos=2, use_l10n=True, force_grouping=grouping)

    return f"{price} {currency}"


@register.filter
def decimal_l10n(value, digits=2):
    """Returns value rounded half up to the given number of digits and formatted for the current locale; a float
    loses its noise first (see ``lfs.core.money.to_decimal``).

    A value that is no number is returned as it is.
    """
    try:
        rounded_num = to_decimal(value).quantize(Decimal(1).scaleb(-int(digits)), rounding=ROUND_HALF_UP)
    except (InvalidOperation, TypeError, ValueError):
        rounded_num = value

    return formats.localize(rounded_num)


@register.filter
def quantity(quantity):
    """Removes the decimal places when they are zero.

    Means "1.0" is transformed to "1", whereas "1.1" and "1.05" are not transformed at all. A Decimal loses its
    trailing zeros (quantities are stored with six decimal places: ``2.500000`` is shown as "2.5").
    """
    if isinstance(quantity, Decimal) and quantity.is_finite():
        return format(quantity.normalize(), "f")
    try:
        number = float(quantity)
    except (TypeError, ValueError):
        return quantity
    return int(number) if number.is_integer() else quantity


@register.filter
def multiply(score, pixel):
    """Returns the result of score * pixel"""
    return score * pixel


@register.filter
def packages(cart_item):
    """
    Returns the packages based on product's package unit and cart items
    amount.
    """
    if isinstance(cart_item.amount, str):
        cart_item_amount = to_quantity(cart_item.amount.replace(",", "."))
    else:
        cart_item_amount = to_quantity(cart_item.amount)

    packing_unit, _ = cart_item.product.get_packing_info()
    if packing_unit:
        return int(math.ceil(round(cart_item_amount / to_quantity(packing_unit), 1)))
    return 0


class CategoryProductPricesGrossNode(Node):
    def __init__(self, product_id):
        self.product_id = template.Variable(product_id)

    def render(self, context):
        request = context.get("request")

        product = self.product_id.resolve(context)
        if not isinstance(product, Product):
            product = Product.objects.get(pk=product)

        if product.is_variant():
            parent = product.parent
        else:
            parent = product

        # A price that excludes tax is shown net, as the product page and the "exc. VAT" below it say (#194).
        kind = "gross" if product.price_includes_tax(request) else "net"

        if parent.category_variant == CATEGORY_VARIANT_CHEAPEST_PRICES:
            if product.get_for_sale():
                info = parent.get_cheapest_price(request, f"standard_price_{kind}")
                context["standard_price"] = info["price"]
                context["standard_price_starting_from"] = info["starting_from"]

            info = parent.get_cheapest_price(request, f"price_{kind}")
            context["price"] = info["price"]
            context["price_starting_from"] = info["starting_from"]

            info = parent.get_cheapest_price(request, f"base_price_{kind}")
            context["base_price"] = info["price"]
            context["base_price_starting_from"] = info["starting_from"]
        else:
            if product.get_for_sale():
                context["standard_price"] = getattr(product, f"get_standard_price_{kind}")(request)
            context["price"] = getattr(product, f"get_price_{kind}")(request)
            context["price_starting_from"] = False

            context["base_price"] = getattr(product, f"get_base_price_{kind}")(request)
            context["base_price_starting_from"] = False

        if product.get_active_packing_unit():
            context["base_packing_price"] = getattr(product, f"get_base_packing_price_{kind}")(request)

        return ""


@register.tag("category_product_prices_gross")
def do_category_product_prices_gross(parser, token):
    """
    Injects all needed gross prices for the default category products view into
    the context. Takes a product or a product id; a product saves the query for it.
    """
    bits = token.contents.split()
    if len(bits) != 2:
        raise TemplateSyntaxError("%s tag needs product id as argument" % bits[0])
    return CategoryProductPricesGrossNode(bits[1])


@register.filter(name="get_price")
def get_price(product, request):
    return product.get_price(request)


@register.filter(name="get_price_gross")
def get_price_gross(product, request):
    return product.get_price_gross(request)


@register.filter(name="get_standard_price")
def get_standard_price(product, request):
    return product.get_standard_price(request)


@register.filter(name="get_for_sale_price")
def get_for_sale_price(product, request):
    return product.get_for_sale_price(request)


@register.filter(name="get_base_price_gross")
def get_base_price_gross(product, request):
    return product.get_base_price_gross(request)


@register.inclusion_tag("lfs/shop/lfs_form.html", takes_context=True)
def lfs_form(context, form):
    """Render form using common form template.
    It is also possible to pass list of fields
    or single field to this tag.
    """
    if isinstance(form, BoundField):
        form = [form]
    context["lfs_form"] = form
    context["lfs_form_is_form"] = hasattr(form, "non_field_errors")
    return context


@register.filter(name="get_pay_link", is_safe=True)
def get_forced_pay_link(order, request=None, force_paid=False):
    """Returns the pay link of an order that can still be paid, or of any order with force_paid=True; else "".

    Registered as the filter ``get_pay_link``.
    """
    if force_paid or order.can_be_paid():
        return order.get_pay_link(request)
    return ""


@register.simple_tag(takes_context=True)
def render_address(context, address, address_type):
    request = context.get("request")
    return mark_safe(address.as_html(request, address_type=address_type))  # noqa: S308 - a rendered (escaped) template


@register.filter
def clean_amount(amount, product):
    return product.get_clean_quantity(amount)
