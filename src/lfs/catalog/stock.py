"""Stock figures of the shop: products out of stock, products running low, and shelf warmers (products in stock
that did not sell lately).

Only products that manage their stock count; products with variants count through their variants. The management
dashboard and add-ons compute their figures with these functions, so they agree.
"""

import datetime
from collections.abc import Iterable
from decimal import Decimal
from typing import TypedDict

from django.db.models import Case, Count, Max, Q, When
from django.utils import timezone

from lfs.catalog.models import Product
from lfs.catalog.settings import PRODUCT_WITH_VARIANTS, VARIANT
from lfs.core.templatetags.lfs_seo_tags import variant_name, variant_options
from lfs.order.figures import NOT_REVENUE_STATES, revenue_orders
from lfs.order.models import OrderItem

# Products out of stock: those that manage their stock and have none left.
OUT_OF_STOCK = Q(manage_stock_amount=True, stock_amount__lte=0)

LOW_STOCK = 8
OUT_OF_STOCK_ROWS = 8
SHELF_WARMERS = 5
SHELF_WARMER_DAYS = 90


class ShelfWarmer(TypedDict):
    """A product in stock that did not sell lately: its stock amount and when it sold last (None when never)."""

    product_id: int
    name: str
    stock: Decimal
    last_sold: datetime.datetime | None


class StockProduct(TypedDict):
    """A product whose stock runs low or is out, named as the shop names it (a variant with its properties), and its
    stock amount."""

    product_id: int
    name: str
    stock: Decimal


class StockVariant(TypedDict):
    """A variant whose stock runs low or is out, by its options (see ``variant_options``), and its stock amount."""

    product_id: int
    options: str
    stock: Decimal


class StockVariants(TypedDict):
    """The variants of a product that a stock rule matches, least stock first, and the number of all its variants."""

    variants: list[StockVariant]
    total: int


def _active_articles() -> Q:
    """The active products and variants (see ``Product.active_q``); products with variants count through their
    variants. Both stock rules start from these."""
    return Product.active_q() & ~Q(sub_type=PRODUCT_WITH_VARIANTS)


def out_of_stock() -> Q:
    """The products out of stock: active products and variants that manage their stock and have none left. The
    dashboard tile "Out of stock" and the stock filter of the product list use this rule."""
    return _active_articles() & OUT_OF_STOCK


def low_stock(threshold: int) -> Q:
    """The products whose stock runs low: active products and variants that manage their stock and have more than
    none and at most ``threshold`` left. Products out of stock are left out (see ``OUT_OF_STOCK``), and products with
    variants count through their variants. The dashboard tile "Low stock" and the stock filter of the product list
    use this rule."""
    return _active_articles() & Q(manage_stock_amount=True, stock_amount__gt=0, stock_amount__lte=threshold)


def listed_low_stock(threshold: int) -> Q:
    """The products of the product list (which shows no variants) whose stock runs low (see ``low_stock``): those
    running low themselves, and those with a variant running low, so each is listed and counted once."""
    variants_low = Product.objects.filter(low_stock(threshold), sub_type=VARIANT).values("parent")
    return ~Q(sub_type=VARIANT) & (low_stock(threshold) | Q(pk__in=variants_low))


def listed_out_of_stock() -> Q:
    """The products of the product list (which shows no variants) that are out of stock: those out of stock
    themselves, and those with a variant out of stock, so each is listed and counted once."""
    variants_out = Product.objects.filter(out_of_stock(), sub_type=VARIANT).values("parent")
    return ~Q(sub_type=VARIANT) & (out_of_stock() | Q(pk__in=variants_out))


def get_products_out_of_stock() -> int | None:
    """Returns the number of products out of stock as the product list filtered by them shows them (a product with
    variants once when one of its variants is out of stock), or None when no product manages its stock."""
    stock = Product.objects.aggregate(
        managed=Count("id", filter=Q(manage_stock_amount=True)),
        out=Count("id", filter=listed_out_of_stock()),
    )
    return stock["out"] if stock["managed"] else None


def count_out_of_stock() -> int | None:
    """Returns the number of products out of stock (see ``out_of_stock``), each variant on its own, as the tile "Out
    of stock" lists them, or None when no product manages its stock."""
    stock = Product.objects.aggregate(
        managed=Count("id", filter=Q(manage_stock_amount=True)), out=Count("id", filter=out_of_stock())
    )
    return stock["out"] if stock["managed"] else None


def get_shelf_warmers(days: int = SHELF_WARMER_DAYS, limit: int | None = SHELF_WARMERS) -> list[ShelfWarmer]:
    """Returns the ``limit`` (None: all) products with the most stock that no revenue order of the last ``days`` days contains, most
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
        .order_by("-stock_amount", "name")[:limit]
    )
    return [
        {"product_id": p.pk, "name": p.get_name(), "stock": p.stock_amount, "last_sold": p.last_sold} for p in products
    ]


def _stock_products(rule: Q, limit: int | None) -> list[StockProduct]:
    """The ``limit`` (None: all) products of ``rule`` with the least stock, least first (then by name and the order
    of the variants)."""
    # A variant without a name of its own goes by its parent's name, as the shop shows it.
    shown_name = Case(When(sub_type=VARIANT, active_name=False, then="parent__name"), default="name")
    products = (
        Product.objects.filter(rule)
        .select_related("parent")
        .order_by("stock_amount", shown_name, "variant_position", "pk")[:limit]
    )
    return [{"product_id": p.pk, "name": variant_name(p), "stock": p.stock_amount} for p in products]


def get_low_stock(threshold: int, limit: int | None = LOW_STOCK) -> list[StockProduct]:
    """Returns the ``limit`` (None: all) products with the least stock among those whose stock runs low (see
    ``low_stock``), least first (then by name)."""
    return _stock_products(low_stock(threshold), limit)


def count_low_stock(threshold: int) -> int:
    """Returns the number of products whose stock runs low (see ``low_stock``), each variant on its own, as the tile
    "Low stock" lists them."""
    return Product.objects.filter(low_stock(threshold)).count()


def get_out_of_stock(limit: int | None = OUT_OF_STOCK_ROWS) -> list[StockProduct]:
    """Returns the ``limit`` (None: all) products out of stock (see ``out_of_stock``) with the least stock, least
    first (then by name): a variant counts on its own, named with its properties."""
    return _stock_products(out_of_stock(), limit)


def get_stock_variants(rule: Q, product_ids: Iterable[int]) -> dict[int, StockVariants]:
    """Returns, for each of the products ``product_ids`` with a variant that ``rule`` (``out_of_stock()`` or
    ``low_stock(threshold)``) matches, these variants, least stock first (then in the order of the variants), and the
    number of all its variants. Products without such a variant are left out."""
    matched = (
        Product.objects.filter(rule, sub_type=VARIANT, parent__in=list(product_ids))
        .select_related("parent")
        .order_by("stock_amount", "variant_position", "pk")
    )
    result: dict[int, StockVariants] = {}
    for variant in matched:
        entry = result.setdefault(variant.parent_id, {"variants": [], "total": 0})
        entry["variants"].append(
            {
                "product_id": variant.pk,
                "options": variant_options(variant) or variant.get_name(),
                "stock": variant.stock_amount,
            }
        )
    totals = Product.objects.filter(parent__in=list(result)).order_by().values("parent").annotate(n=Count("pk"))
    for row in totals:
        result[row["parent"]]["total"] = row["n"]
    return result
