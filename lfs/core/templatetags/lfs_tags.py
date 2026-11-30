import math
import logging

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP


from django import template
from django.conf import settings
from django.core.cache import cache
from django.urls import reverse
from django.utils import formats
from django.forms import BoundField
from django.template import Node, TemplateSyntaxError
from django.utils.safestring import mark_safe
from django.utils.translation import gettext_lazy as _

import lfs.catalog.utils
import lfs.core.utils
from lfs.caching.utils import get_cache_group_id
from lfs.catalog.models import Category
from lfs.catalog.settings import VARIANT
from lfs.catalog.settings import CATEGORY_VARIANT_CHEAPEST_PRICES
from lfs.catalog.settings import SORTING_MAP
from lfs.catalog.models import Product
from lfs.catalog.models import PropertyOption
from lfs.catalog.settings import PRODUCT_TYPE_LOOKUP
from lfs.core.models import Action
from lfs.manufacturer.models import Manufacturer
from lfs.page.models import Page
from lfs.shipping import utils as shipping_utils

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
        if getattr(settings, "LFS_IS_LOCAL", False):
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
    order = request.session.get("order")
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
def sorting(context):
    """ """
    request = context.get("request")
    sorting = request.session.get("sorting")
    # prepare list of available sort options, sorted by SORTING_MAP_ORDER
    sort_options = []
    for item in SORTING_MAP:
        sort_options.append(item)
    return {"current": sorting, "sort_options": sort_options}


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


@register.inclusion_tag("lfs/catalog/product_navigation.html", takes_context=True)
def product_navigation(context, product):
    """Provides previous and next product links."""
    request = context.get("request")

    try:
        default_sorting = settings.LFS_PRODUCTS_SORTING
    except AttributeError:
        default_sorting = "effective_price"
    sorting = request.session.get("sorting", default_sorting)
    if sorting.strip() == "":
        sorting = "effective_price"
        request.session["sorting"] = sorting

    slug = product.slug

    # To calculate the position we take only STANDARD_PRODUCT into account.
    # That means if the current product is a VARIANT we switch to its parent
    # product.
    if product.is_variant():
        product = product.parent
        slug = product.slug

    # prepare cache key for product_navigation group
    # used to invalidate cache for all product_navigations at once
    pn_cache_key = get_cache_group_id("product_navigation")

    # if there is last_manufacturer then product was visited from manufacturer view
    # as category view removes last_manufacturer from the session
    lm = request.session.get("last_manufacturer")
    if lm and product.manufacturer == lm:
        cache_key = "%s-%s-product-navigation-manufacturer-%s" % (
            settings.CACHE_MIDDLEWARE_KEY_PREFIX,
            pn_cache_key,
            slug,
        )
        res = cache.get(cache_key)
        if res and sorting in res:
            return res[sorting]

        products = Product.objects.filter(manufacturer=lm)
    else:
        category = product.get_current_category(request)
        if category is None:
            return {"display": False}
        else:
            cache_key = "%s-%s-product-navigation-%s" % (settings.CACHE_MIDDLEWARE_KEY_PREFIX, pn_cache_key, slug)
            res = cache.get(cache_key)
            if res and sorting in res:
                return res[sorting]

            # First we collect all sub categories. This and using the in operator makes
            # batching more easier
            categories = [category]

            if category.show_all_products:
                categories.extend(category.get_all_children())

            products = Product.objects.filter(categories__in=categories)

    # This is necessary as we display non active products to superusers.
    # So we have to take care for the product navigation too.
    if not request.user.is_superuser:
        products = products.filter(active=True)
    products = products.exclude(sub_type=VARIANT).distinct().order_by(sorting)

    product_slugs = list(products.values_list("slug", flat=True))
    product_index = product_slugs.index(slug)

    if product_index > 0:
        previous = product_slugs[product_index - 1]
    else:
        previous = None

    total = len(product_slugs)
    if product_index < total - 1:
        next_product = product_slugs[product_index + 1]
    else:
        next_product = None

    result = {
        "display": True,
        "previous": previous,
        "next": next_product,
        "current": product_index + 1,
        "total": total,
    }

    cache.set(cache_key, {"sorting": result})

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


class CheapestVariantNode(Node):
    """
    Node for do_cheapest_variant.
    """

    def __init__(self, product_id):
        self.product_id = template.Variable(product_id)

    def render(self, context):
        product_id = self.product_id.resolve(context)
        request = context.get("request")
        cheapest_variant = None
        min_price = None
        for variant in Product.objects.filter(parent__id=product_id):
            price = variant.get_price_gross(request)
            if price == 0:
                continue
            if (min_price is None) or (price < min_price):
                cheapest_variant = variant
                min_price = price

        context["cheapest_variant"] = cheapest_variant
        return ""


@register.tag("cheapest_variant")
def do_cheapest_variant(parser, token):
    """
    Returns the cheapest variant for the product with given id.
    """
    bits = token.contents.split()
    len_bits = len(bits)
    if len_bits != 2:
        raise TemplateSyntaxError("%s tag needs product id as argument" % bits[0])
    return CheapestVariantNode(bits[1])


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


@register.inclusion_tag("lfs/catalog/top_level_categories.html", takes_context=True)
def top_level_categories(context):
    """Displays the top level categories."""
    request = context.get("request")
    obj = context.get("product") or context.get("category")

    categories = []
    top_category = lfs.catalog.utils.get_current_top_category(request, obj)

    for category in Category.objects.filter(parent=None)[:4]:
        if top_category:
            current = top_category.id == category.id
        else:
            current = False

        categories.append(
            {
                "url": category.get_absolute_url(),
                "name": category.name,
                "current": current,
            }
        )

    return {
        "categories": categories,
    }


class TopLevelCategory(Node):
    """Calculates the current top level category."""

    def render(self, context):
        request = context.get("request")
        obj = context.get("product") or context.get("category")

        top_level_category = lfs.catalog.utils.get_current_top_category(request, obj)
        context["top_level_category"] = top_level_category.name
        return ""


@register.tag("top_level_category")
def do_top_level_category(parser, token):
    """Calculates the current top level category."""
    bits = token.contents.split()
    len_bits = len(bits)
    if len_bits != 1:
        raise TemplateSyntaxError(_("%s tag needs no argument") % bits[0])

    return TopLevelCategory()


class CartInformationNode(Node):
    """ """

    def render(self, context):
        request = context.get("request")
        cart = lfs.cart.utils.get_cart(request)
        if cart is None:
            amount_of_items = 0
            price = 0.0
        else:
            amount_of_items = cart.get_amount_of_items()
            price = cart.get_price_gross(request, total=True)

        context["cart_amount_of_items"] = amount_of_items
        context["cart_price"] = price
        return ""


@register.tag("cart_information")
def do_cart_information(parser, token):
    """Calculates cart informations."""
    bits = token.contents.split()
    len_bits = len(bits)
    if len_bits != 1:
        raise TemplateSyntaxError(_("%s tag needs no argument") % bits[0])

    return CartInformationNode()


class CurrentCategoryNode(Node):
    """ """

    def render(self, context):
        request = context.get("request")
        product = context.get("product")

        context["current_category"] = product.get_current_category(request)
        return ""


@register.tag("current_category")
def do_current_category(parser, token):
    """Calculates current category."""
    bits = token.contents.split()
    len_bits = len(bits)
    if len_bits != 2:
        raise TemplateSyntaxError(_("%s tag needs product as argument") % bits[0])

    return CurrentCategoryNode()


class ComeFromPageNode(Node):
    """ """

    def render(self, context):
        request = context.get("request")
        product = context.get("product")

        context["come_from_page"] = product.get_come_from_page(request)
        return ""


@register.tag("come_from_page")
def do_come_from_page(parser, token):
    """Calculates current manufacturer or category."""
    bits = token.contents.split()
    len_bits = len(bits)
    if len_bits != 2:
        raise TemplateSyntaxError(_("%s tag needs product as argument") % bits[0])

    return ComeFromPageNode()


# TODO: Move this to shop utils or similar
def get_slug_from_request(request):
    """Returns the slug of the currently displayed category."""
    slug = request.path.split("/")[-1]
    try:
        int(slug)
    except ValueError:
        pass
    else:
        slug = request.path.split("/")[-2]

    return slug


@register.filter
def currency(value, request=None, grouping=True):
    """
    Returns the formatted currency string based on LFS settings.

    Args:
        value (float): The numeric value to be formatted as currency.
        request (HttpRequest, optional): The HTTP request object. Defaults to None.
        grouping (bool, optional): Whether to use grouping for thousands. Defaults to True.

    Returns:
        str: The formatted currency string with the currency symbol and value.
    """
    try:
        rounded_num = Decimal(value).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    except (InvalidOperation, TypeError, ValueError):
        # No price (None) or no number: shown as zero, formatted like any other price.
        rounded_num = Decimal("0.00")

    currency = getattr(settings, "LFS_CURRENCY", "EUR")
    price = formats.localize(rounded_num)

    return f"{price} {currency}"


@register.filter
def decimal_l10n(value, digits=2):
    """Returns value rounded half up to the given number of digits and formatted for the current locale.

    A value that is no number is returned as it is.
    """
    try:
        rounded_num = Decimal(value).quantize(Decimal(1).scaleb(-int(digits)), rounding=ROUND_HALF_UP)
    except (InvalidOperation, TypeError, ValueError):
        rounded_num = value

    return formats.localize(rounded_num)


@register.filter
def quantity(quantity):
    """Removes the decimal places when they are zero.

    Means "1.0" is transformed to "1", whereas "1.1" and "1.05" are not transformed at all.
    """
    try:
        number = float(quantity)
    except (TypeError, ValueError):
        return quantity
    return int(number) if number.is_integer() else quantity


@register.filter
def sub_type_name(sub_type, arg=None):
    """Returns the sub type name for the sub type with passed sub_type id."""
    try:
        return PRODUCT_TYPE_LOOKUP[sub_type]
    except KeyError:
        return ""


@register.filter
def multiply(score, pixel):
    """Returns the result of score * pixel"""
    return score * pixel


@register.filter
def option_name(option_id):
    """Returns the option name for option with passed id."""
    try:
        option_id = int(float(option_id))
    except ValueError:
        pass

    try:
        option = PropertyOption.objects.get(pk=option_id)
    except (PropertyOption.DoesNotExist, ValueError):
        return option_id
    else:
        return option.name


@register.filter
def option_name_for_property_value(property_value):
    """Returns the value or the option name for passed property_value"""
    if property_value.property.is_select_field:
        try:
            option_id = int(float(property_value.value))
        except ValueError:
            return property_value.value

        try:
            option = PropertyOption.objects.get(pk=option_id)
        except (PropertyOption.DoesNotExist, ValueError):
            return option_id
        else:
            return option.name

    return property_value.value


@register.filter
def packages(cart_item):
    """
    Returns the packages based on product's package unit and cart items
    amount.
    """
    if isinstance(cart_item.amount, str):
        cart_item_amount = float(cart_item.amount.replace(",", "."))
    else:
        cart_item_amount = cart_item.amount

    packing_unit, _ = cart_item.product.get_packing_info()
    if packing_unit:
        return int(math.ceil(round(cart_item_amount / packing_unit, 1)))
    return 0


class CategoryProductPricesGrossNode(Node):
    def __init__(self, product_id):
        self.product_id = template.Variable(product_id)

    def render(self, context):
        request = context.get("request")

        product_id = self.product_id.resolve(context)
        product = Product.objects.get(pk=product_id)

        if product.is_variant():
            parent = product.parent
        else:
            parent = product

        if parent.category_variant == CATEGORY_VARIANT_CHEAPEST_PRICES:
            if product.get_for_sale():
                info = parent.get_cheapest_standard_price_gross(request)
                context["standard_price"] = info["price"]
                context["standard_price_starting_from"] = info["starting_from"]

            info = parent.get_cheapest_price_gross(request)
            context["price"] = info["price"]
            context["price_starting_from"] = info["starting_from"]

            info = parent.get_cheapest_base_price_gross(request)
            context["base_price"] = info["price"]
            context["base_price_starting_from"] = info["starting_from"]
        else:
            if product.get_for_sale():
                context["standard_price"] = product.get_standard_price_gross(request)
            context["price"] = product.get_price_gross(request)
            context["price_starting_from"] = False

            context["base_price"] = product.get_base_price_gross(request)
            context["base_price_starting_from"] = False

        if product.get_active_packing_unit():
            context["base_packing_price"] = product.get_base_packing_price_gross(request)

        return ""


@register.tag("category_product_prices_gross")
def do_category_product_prices_gross(parser, token):
    """
    Injects all needed gross prices for the default category products view into
    the context.
    """
    bits = token.contents.split()
    if len(bits) != 2:
        raise TemplateSyntaxError("%s tag needs product id as argument" % bits[0])
    return CategoryProductPricesGrossNode(bits[1])


class CategoryProductPricesNetNode(Node):
    def __init__(self, product_id):
        self.product_id = template.Variable(product_id)

    def render(self, context):
        request = context.get("request")

        product_id = self.product_id.resolve(context)
        product = Product.objects.get(pk=product_id)

        if product.is_variant():
            parent = product.parent
        else:
            parent = product

        if parent.category_variant == CATEGORY_VARIANT_CHEAPEST_PRICES:
            if product.get_for_sale():
                info = parent.get_cheapest_standard_price_net(request)
                context["standard_price"] = info["price"]
                context["standard_price_starting_from"] = info["starting_from"]

            info = parent.get_cheapest_price_net(request)
            context["price"] = info["price"]
            context["price_starting_from"] = info["starting_from"]

            info = parent.get_cheapest_base_price_net(request)
            context["base_price"] = info["price"]
            context["base_price_starting_from"] = info["starting_from"]
        else:
            if product.get_for_sale():
                context["standard_price"] = product.get_standard_price_net(request)
            context["price"] = product.get_price_net(request)
            context["price_starting_from"] = False

            context["base_price"] = product.get_base_price_net(request)
            context["base_price_starting_from"] = False

        if product.get_active_packing_unit():
            context["base_packing_price"] = product.get_base_packing_price_net(request)

        return ""


@register.tag("category_product_prices_net")
def do_category_product_prices_net(parser, token):
    """
    Injects all needed net prices for the default category products view into
    the context.
    """
    bits = token.contents.split()
    if len(bits) != 2:
        raise TemplateSyntaxError("%s tag needs product id as argument" % bits[0])
    return CategoryProductPricesNetNode(bits[1])


class CategoryProductPricesNode(Node):
    def __init__(self, product_id):
        self.product_id = template.Variable(product_id)

    def render(self, context):
        request = context.get("request")

        product_id = self.product_id.resolve(context)
        product = Product.objects.get(pk=product_id)

        if product.is_variant():
            parent = product.parent
        else:
            parent = product

        if parent.category_variant == CATEGORY_VARIANT_CHEAPEST_PRICES:
            if product.get_for_sale():
                info = parent.get_cheapest_standard_price(request)
                context["standard_price"] = info["price"]
                context["standard_price_starting_from"] = info["starting_from"]

            info = parent.get_cheapest_price(request)
            context["price"] = info["price"]
            context["price_starting_from"] = info["starting_from"]

            info = parent.get_cheapest_base_price(request)
            context["base_price"] = info["price"]
            context["base_price_starting_from"] = info["starting_from"]
        else:
            if product.get_for_sale():
                context["standard_price"] = product.get_standard_price(request)
            context["price"] = product.get_price(request)
            context["price_starting_from"] = False

            context["base_price"] = product.get_base_price(request)
            context["base_price_starting_from"] = False

        if product.get_active_packing_unit():
            context["base_packing_price"] = product.get_base_packing_price(request)

        return ""


@register.tag("category_product_prices")
def do_category_product_prices(parser, token):
    """
    Injects all needed stored prices for the default category products view into
    the context.
    """
    bits = token.contents.split()
    if len(bits) != 2:
        raise TemplateSyntaxError("%s tag needs product id as argument" % bits[0])
    return CategoryProductPricesNode(bits[1])


@register.filter(name="get_price")
def get_price(product, request):
    return product.get_price(request)


@register.filter(name="get_price_net")
def get_price_net(product, request):
    return product.get_price_net(request)


@register.filter(name="get_price_gross")
def get_price_gross(product, request):
    return product.get_price_gross(request)


@register.filter(name="get_standard_price")
def get_standard_price(product, request):
    return product.get_standard_price(request)


@register.filter(name="get_standard_price_net")
def get_standard_price_net(product, request):
    return product.get_standard_price_net(request)


@register.filter(name="get_standard_price_gross")
def get_standard_price_gross(product, request):
    return product.get_standard_price_gross(request)


@register.filter(name="get_for_sale_price")
def get_for_sale_price(product, request):
    return product.get_for_sale_price(request)


@register.filter(name="get_for_sale_price_net")
def get_for_sale_price_net(product, request):
    return product.get_for_sale_price_net(request)


@register.filter(name="get_for_sale_price_gross")
def get_for_sale_price_gross(product, request):
    return product.get_for_sale_price_gross(request)


@register.filter(name="get_base_price")
def get_base_price(product, request):
    return product.get_base_price(request)


@register.filter(name="get_base_price_net")
def get_base_price_net(product, request):
    return product.get_base_price_net(request)


@register.filter(name="get_base_price_gross")
def get_base_price_gross(product, request):
    return product.get_base_price_gross(request)


@register.filter(name="get_base_packing_price")
def get_base_packing_price(product, request):
    return product.get_base_packing_price(request)


@register.filter(name="get_base_packing_price_net")
def get_base_packing_price_net(product, request):
    return product.get_base_packing_price_net(request)


@register.filter(name="get_base_packing_price_gross")
def get_base_packing_price_gross(product, request):
    return product.get_base_packing_price_gross(request)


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
def get_pay_link(order, request):
    """Returns pay link for given order."""
    return order.get_pay_link(request)


@register.filter(name="get_pay_link", is_safe=True)
def get_forced_pay_link(order, request=None, force_paid=False):
    """Only return pay link for not paid orders unless force_paid=True"""
    if force_paid or order.can_be_paid():
        return order.get_pay_link(request)
    return ""


@register.simple_tag(takes_context=True)
def render_address(context, address, address_type):
    request = context.get("request")
    return mark_safe(address.as_html(request, type=address_type))


@register.filter
def clean_amount(amount, product):
    return product.get_clean_quantity(amount)
