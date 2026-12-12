"""Stock figures of the shop: products out of stock, products running low, and shelf warmers (products in stock
that did not sell lately).

Only products that manage their stock count; products with variants count through their variants. The management
dashboard and add-ons compute their figures with these functions, so they agree.
"""

import datetime
from typing import TypedDict

from django.db.models import Count, Max, Q
from django.utils import timezone

from lfs.catalog.models import Product
from lfs.catalog.settings import PRODUCT_WITH_VARIANTS, VARIANT
from lfs.order.figures import NOT_REVENUE_STATES, revenue_orders
from lfs.order.models import OrderItem

# Products out of stock: those that manage their stock and have none left.
OUT_OF_STOCK = Q(manage_stock_amount=True, stock_amount__lte=0)

LOW_STOCK = 10
SHELF_WARMERS = 5
SHELF_WARMER_DAYS = 90


class ShelfWarmer(TypedDict):
    """A product in stock that did not sell lately: its stock amount and when it sold last (None when never)."""

    product_id: int
    name: str
    stock: float
    last_sold: datetime.datetime | None


class LowStockProduct(TypedDict):
    """A product whose stock runs low, and its stock amount."""

    product_id: int
    name: str
    stock: float


def low_stock(threshold: int) -> Q:
    """The products whose stock runs low: active products and variants that manage their stock and have more than
    none and at most ``threshold`` left. Products out of stock are left out (see ``OUT_OF_STOCK``), and products with
    variants count through their variants. The dashboard tile "Low stock" and the stock filter of the product list
    use this rule."""
    return Q(active=True, manage_stock_amount=True, stock_amount__gt=0, stock_amount__lte=threshold) & ~Q(
        sub_type=PRODUCT_WITH_VARIANTS
    )


def listed_low_stock(threshold: int) -> Q:
    """The products of the product list (which shows no variants) whose stock runs low (see ``low_stock``): those
    running low themselves, and those with a variant running low, so each is listed and counted once."""
    variants_low = Product.objects.filter(low_stock(threshold), sub_type=VARIANT).values("parent")
    return ~Q(sub_type=VARIANT) & (low_stock(threshold) | Q(pk__in=variants_low))


def listed_out_of_stock() -> Q:
    """The products of the product list (which shows no variants) that are out of stock: those out of stock
    themselves, and those with a variant out of stock, so each is listed and counted once."""
    variants_out = Product.objects.filter(OUT_OF_STOCK, sub_type=VARIANT).values("parent")
    return ~Q(sub_type=VARIANT) & (OUT_OF_STOCK | Q(pk__in=variants_out))


def get_products_out_of_stock() -> int | None:
    """Returns the number of products out of stock as the product list filtered by them shows them (a product with
    variants once when one of its variants is out of stock), or None when no product manages its stock."""
    stock = Product.objects.aggregate(
        managed=Count("id", filter=Q(manage_stock_amount=True)),
        out=Count("id", filter=listed_out_of_stock()),
    )
    return stock["out"] if stock["managed"] else None


def get_shelf_warmers(days: int = SHELF_WARMER_DAYS) -> list[ShelfWarmer]:
    """Returns the 5 products with the most stock that no revenue order of the last ``days`` days contains, most
    stock first (then by name).

    Only active products and variants that manage their stock, have some, and exist for ``days`` days at least (a
    new product has not had the time to sell); products with variants count through their variants.
    """
    since = timezone.now() - datetime.timedelta(days=days)
    sold_lately = OrderItem.objects.filter(
        order__in=revenue_orders().filter(created__gte=since), product__isnull=False
    ).values("product_id")
    products = (
        Product.objects.filter(active=True, manage_stock_amount=True, stock_amount__gt=0, creation_date__lte=since)
        .exclude(sub_type=PRODUCT_WITH_VARIANTS)
        .exclude(pk__in=sold_lately)
        .annotate(last_sold=Max("orderitem__order__created", filter=~Q(orderitem__order__state__in=NOT_REVENUE_STATES)))
        .select_related("parent")
        .order_by("-stock_amount", "name")[:SHELF_WARMERS]
    )
    return [
        {"product_id": p.pk, "name": p.get_name(), "stock": p.stock_amount, "last_sold": p.last_sold} for p in products
    ]


def get_low_stock(threshold: int, limit: int = LOW_STOCK) -> list[LowStockProduct]:
    """Returns the ``limit`` products with the least stock among those whose stock runs low (see ``low_stock``),
    least first (then by name)."""
    products = Product.objects.filter(low_stock(threshold)).select_related("parent").order_by("stock_amount", "name")
    products = products[:limit]
    return [{"product_id": p.pk, "name": p.get_name(), "stock": p.stock_amount} for p in products]
