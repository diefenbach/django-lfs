"""Ordered lists of products that the shop manager picks by hand: topsellers and featured products.

Both lists store one entry per product with a position. The management saves a list as a whole: the products in their
new order, from which entries are added, removed and renumbered (10, 20, 30, ...). Ids come from requests: they are
checked first, and ``InvalidIds`` is raised without changing anything when one does not fit. The products to pick
from are offered in the order of the names the shop shows (``by_shown_name``).
"""

from collections.abc import Callable, Iterable

from django.db import transaction
from django.db.models import Case, F, QuerySet, Value, When
from django.db.models.functions import Coalesce, Replace

from lfs.catalog.models import Product
from lfs.catalog.settings import VARIANT
from lfs.marketing.models import FeaturedProduct, Topseller

ProductList = type[Topseller] | type[FeaturedProduct]
Entry = Topseller | FeaturedProduct


def by_shown_name(products: QuerySet[Product]) -> QuerySet[Product]:
    """Order products by the name the shop shows (``Product.get_name``): a variant that takes its parent's name is
    sorted by it, so it stands right after its parent, followed by the other variants in their position."""
    parent_name = Coalesce(F("parent__name"), Value(""))
    shown_name = Case(
        When(sub_type=VARIANT, active_name=False, parent__isnull=False, then=F("parent__name")),
        When(sub_type=VARIANT, then=Replace(F("name"), Value("%P"), parent_name)),
        default=F("name"),
    )
    variant = Case(When(sub_type=VARIANT, then=Value(1)), default=Value(0))
    return (
        products.select_related("parent")
        .annotate(shown_name=shown_name, is_variant_row=variant)
        .order_by("shown_name", "is_variant_row", "variant_position", "pk")
    )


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
