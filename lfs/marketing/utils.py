from datetime import timedelta

from django.conf import settings
from django.core.cache import cache
from django.db.models import QuerySet
from django.utils import timezone

from lfs.marketing.models import OrderRatingMail, Topseller
from lfs.marketing.models import ProductSales
from lfs.order.models import Order
from lfs.order.settings import CLOSED
from lfs.order.models import OrderItem


def calculate_product_sales():
    """Calculates and saves total product sales."""
    ProductSales.objects.all().delete()

    products = {}
    for order_item in OrderItem.objects.filter(product__isnull=False):
        if order_item.product.is_variant():
            product = order_item.product.parent
            if product is None:
                continue
        else:
            product = order_item.product

        if product.id not in products:
            products[product.id] = [product, 0]
        products[product.id][1] += order_item.product_amount

    for product_id, data in products.items():
        product, created = ProductSales.objects.get_or_create(product=data[0])
        product.sales = data[1]
        product.save()


def get_orders(days=14):
    """Returns closed orders which are closed for given amount of days."""
    limit = timezone.now() - timedelta(days=days)

    orders = Order.objects.filter(state=CLOSED, state_modified__lte=limit)
    return orders


def get_orders_due_for_rating_mail() -> QuerySet[Order]:
    """Returns the orders the rating mails go to: closed for 14 days and without a rating mail yet, the newest order
    first."""
    return get_orders().exclude(pk__in=OrderRatingMail.objects.values("order_id")).order_by("-created", "-pk")


def get_topseller(limit=5):
    """Returns products with the most sales. Limited by given limit."""
    cache_key = "%s-topseller" % settings.CACHE_MIDDLEWARE_KEY_PREFIX
    topseller = cache.get(cache_key)
    if topseller is not None:
        return topseller[:limit]

    products = []
    # The portlet shows image and price of each product; loaded here, they cost no query per product.
    for explicit_ts in Topseller.objects.select_related("product").prefetch_related("product__images"):
        if explicit_ts.product.is_active():
            products.append(explicit_ts.product)

    cache.set(cache_key, products)
    return products[:limit]


def get_topseller_for_category(category, limit=5):
    """Returns the active products with the most sales within ``category`` and its subcategories, each once, with
    the explicit topsellers of these categories placed at their positions. Limited by ``limit``.

    The cache holds the list with the limit it was computed for; a call with a larger limit computes it again. The
    cache listeners delete it when orders or topsellers change.
    """
    cache_key = "%s-topseller-%s" % (settings.CACHE_MIDDLEWARE_KEY_PREFIX, category.id)
    cached = cache.get(cache_key)
    # An entry of an older version is a plain list: compute it again.
    if isinstance(cached, dict) and cached["limit"] >= limit:
        return cached["products"][:limit]

    category_ids = [category.id] + [c.id for c in category.get_all_children()]

    pss = (
        ProductSales.objects.filter(product__categories__in=category_ids, product__active=True)
        .distinct()
        .select_related("product")
        .prefetch_related("product__images")
        .order_by("-sales")[:limit]
    )

    objects = [ps.product for ps in pss]
    explicit = (
        Topseller.objects.filter(product__categories__in=category_ids)
        .distinct()
        .select_related("product")
        .prefetch_related("product__images")
    )
    for explicit_ts in explicit:
        if explicit_ts.product.is_active():
            # Remove explicit_ts if it's already in the object list
            if explicit_ts.product in objects:
                objects.pop(objects.index(explicit_ts.product))

            # Then reinsert the explicit_ts on the given position
            position = explicit_ts.position - 1
            if position < 0:
                position = 0
            objects.insert(position, explicit_ts.product)

    objects = objects[:limit]
    cache.set(cache_key, {"limit": limit, "products": objects})
    return objects
