"""Ordered lists of products that the shop manager picks by hand: topsellers and featured products.

Both lists store one entry per product with a position. The management saves a list as a whole: the products in their
new order, from which entries are added, removed and renumbered (10, 20, 30, ...). Ids come from requests: they are
checked first, and ``InvalidIds`` is raised without changing anything when one does not fit.
"""

from collections.abc import Callable, Iterable

from django.db import transaction

from lfs.catalog.models import Product
from lfs.marketing.models import FeaturedProduct, Topseller

ProductList = type[Topseller] | type[FeaturedProduct]
Entry = Topseller | FeaturedProduct


class InvalidIds(ValueError):
    """Raised when ids sent to change a product list do not fit it; nothing has been changed."""


def parse_ids(values: Iterable[object]) -> list[int]:
    """Return the given values as ids. Raises ``InvalidIds`` for a value that is not a positive whole number or that
    is given twice."""
    ids = []
    for value in values:
        try:
            id_ = int(str(value))
        except ValueError:
            raise InvalidIds(f"Not an id: {value!r}") from None
        if id_ < 1 or id_ in ids:
            raise InvalidIds(f"Invalid or repeated id: {value!r}")
        ids.append(id_)
    return ids


@transaction.atomic
def save_list(
    model: ProductList, product_ids: list[int], before_delete: Callable[[Entry], object] | None = None
) -> None:
    """Make the list hold exactly the given products in this order: entries of other products are removed
    (``before_delete`` is called with each first), missing ones are added, and all get the positions 10, 20, 30, ...
    Raises ``InvalidIds`` for an unknown product."""
    known = set(Product.objects.filter(pk__in=product_ids).values_list("pk", flat=True))
    unknown = [id_ for id_ in product_ids if id_ not in known]
    if unknown:
        raise InvalidIds(f"Unknown products: {unknown}")

    entries = {entry.product_id: entry for entry in model.objects.all()}
    for product_id, entry in entries.items():
        if product_id not in product_ids:
            if before_delete:
                before_delete(entry)
            entry.delete()
    for index, product_id in enumerate(product_ids):
        entry = entries.get(product_id) or model(product_id=product_id)
        entry.position = (index + 1) * 10
        entry.save()
