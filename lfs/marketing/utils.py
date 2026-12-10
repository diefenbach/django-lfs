from datetime import timedelta

from django.conf import settings
from django.core.cache import cache
from django.db.models import DateTimeField, ExpressionWrapper, F, QuerySet
from django.utils import timezone

from lfs.core.models import Shop
from lfs.core.utils import get_default_shop
from lfs.marketing.models import OrderRatingMail, Topseller
from lfs.marketing.models import ProductSales
from lfs.order.models import Order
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


def _closed_orders_with_rating_mail_due(shop: Shop | None = None) -> QuerySet[Order]:
    """The orders that may still get a rating mail: in one of the shop's ``rating_mail_states`` (closed by default)
    since at most its ``rating_mail_max_age`` days, each annotated with ``rating_mail_due``: the time it becomes due,
    the shop's ``rating_mail_delay`` days after its last change of state. The one place that computes when an order is
    due."""
    shop = shop or get_default_shop()
    oldest = timezone.now() - timedelta(days=shop.rating_mail_max_age)
    return Order.objects.filter(state__in=shop.rating_mail_states, state_modified__gte=oldest).annotate(
        rating_mail_due=ExpressionWrapper(
            F("state_modified") + timedelta(days=shop.rating_mail_delay), output_field=DateTimeField()
        )
    )


def get_orders(shop: Shop | None = None) -> QuerySet[Order]:
    """The orders due for a rating mail by time: in one of the shop's ``rating_mail_states`` since at least its
    ``rating_mail_delay`` and at most its ``rating_mail_max_age`` days, whether a mail went out already or not."""
    return _closed_orders_with_rating_mail_due(shop).filter(rating_mail_due__lte=timezone.now())


def get_orders_due_for_rating_mail(shop: Shop | None = None) -> QuerySet[Order]:
    """Returns the orders the rating mails go to: due by time (``get_orders``) and without a rating mail yet, the
    newest order first."""
    return get_orders(shop).exclude(pk__in=OrderRatingMail.objects.values("order_id")).order_by("-created", "-pk")


def get_orders_waiting_for_rating_mail(shop: Shop | None = None) -> QuerySet[Order]:
    """The orders without a rating mail that are due or become due, the earliest due first, each with
    ``rating_mail_due`` (see ``_closed_orders_with_rating_mail_due``)."""
    return (
        _closed_orders_with_rating_mail_due(shop)
        .exclude(pk__in=OrderRatingMail.objects.values("order_id"))
        .order_by("rating_mail_due", "pk")
    )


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
