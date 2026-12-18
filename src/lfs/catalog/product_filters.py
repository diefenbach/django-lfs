"""Filtering products by a search query, name, SKU, type, price calculator, stock and status, as the product list of
the management does.

The management parses its session values and calls ``filter_products``; add-ons call it with typed values, so both
find the same products.
"""

from django.db.models import Q, QuerySet

from lfs.catalog.models import Product
from lfs.catalog.stock import listed_low_stock, listed_out_of_stock
from lfs.core.utils import get_default_shop


def filter_products(
    products: QuerySet[Product],
    *,
    query: str = "",
    name: str = "",
    sku: str = "",
    sub_type: str = "",
    price_calculator: str = "",
    out_of_stock: bool = False,
    low_stock_threshold: int | None = None,
    active: bool | None = None,
) -> QuerySet[Product]:
    """Returns the ``products`` that match every given filter; a filter that is empty, False or None is left open.

    ``query`` matches the name or the SKU, ``name`` the name or the short description, ``sku`` the SKU, each ignoring
    case. ``price_calculator`` is the dotted path of a price calculator; the shop's own also matches the products
    without one, which use the shop's. ``out_of_stock`` and ``low_stock_threshold`` keep the products out of stock
    or running low up to that threshold as the product list lists them (see ``listed_out_of_stock`` and
    ``listed_low_stock``): a product with variants for its variants.
    """
    query = query.strip()
    if query:
        products = products.filter(Q(name__icontains=query) | Q(sku__icontains=query))
    name = name.strip()
    if name:
        products = products.filter(Q(name__icontains=name) | Q(short_description__icontains=name))
    sku = sku.strip()
    if sku:
        products = products.filter(sku__icontains=sku)
    if sub_type:
        products = products.filter(sub_type=sub_type)
    if price_calculator:
        if price_calculator == get_default_shop().price_calculator:
            products = products.filter(Q(price_calculator=price_calculator) | Q(price_calculator__isnull=True))
        else:
            products = products.filter(price_calculator=price_calculator)
    if out_of_stock:
        products = products.filter(listed_out_of_stock())
    if low_stock_threshold is not None:
        products = products.filter(listed_low_stock(low_stock_threshold))
    if active is not None:
        products = products.filter(active=active)
    return products
