"""Ordered lists of products that the shop manager picks by hand: topsellers and featured products.

Both lists store one entry per product with a position; these functions add, remove and sort entries and keep the
positions at 10, 20, 30, ... Ids come from requests: every function checks all ids first and raises
``InvalidIds`` without changing anything when one does not fit.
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


def parse_form_ids(keys: Iterable[str]) -> list[int]:
    """Return the ids of the form fields named ``product-<id>`` in their order; other fields are ignored. Raises
    ``InvalidIds`` like ``parse_ids``, and when there is no such field: a request to add or remove nothing is a
    mistake (such as a drop that lost its rows), not a change to report as saved."""
    ids = parse_ids(key.removeprefix("product-") for key in keys if key.startswith("product-"))
    if not ids:
        raise InvalidIds("No products given")
    return ids


def parse_position(value: str | None) -> int | None:
    """Return the index at which products are to be inserted, or None (at the end) when no value is given. Raises
    ``InvalidIds`` for a value that is not a whole number of 0 or more."""
    if value is None or value == "":
        return None
    try:
        position = int(value)
    except ValueError:
        raise InvalidIds(f"Not a position: {value!r}") from None
    if position < 0:
        raise InvalidIds(f"Negative position: {value!r}")
    return position


@transaction.atomic
def add_products(model: ProductList, product_ids: list[int], position: int | None = None) -> None:
    """Add the products to the list in the given order, starting at index ``position`` (at the end when None or
    beyond the end). Raises ``InvalidIds`` for an unknown product or one that is already in the list."""
    known = set(Product.objects.filter(pk__in=product_ids).values_list("pk", flat=True))
    listed = set(model.objects.filter(product_id__in=product_ids).values_list("product_id", flat=True))
    wrong = [id_ for id_ in product_ids if id_ not in known or id_ in listed]
    if wrong:
        raise InvalidIds(f"Unknown or already listed products: {wrong}")

    entries = _ordered(model)
    index = len(entries) if position is None else min(position, len(entries))
    new = [model(product_id=id_) for id_ in product_ids]
    _renumber(entries[:index] + new + entries[index:])


@transaction.atomic
def remove_entries(
    model: ProductList, entry_ids: list[int], before_delete: Callable[[Entry], object] | None = None
) -> None:
    """Remove the entries from the list and renumber the rest; ``before_delete`` is called with each entry before it
    is deleted. Raises ``InvalidIds`` for an id that is not an entry of the list."""
    for entry in _entries(model, entry_ids):
        if before_delete:
            before_delete(entry)
        entry.delete()
    _renumber(_ordered(model))


@transaction.atomic
def sort_entries(model: ProductList, entry_ids: list[int]) -> None:
    """Put the entries in the given order, followed by entries that were not given in their old order. Raises
    ``InvalidIds`` for an id that is not an entry of the list."""
    sorted_entries = _entries(model, entry_ids)
    rest = [entry for entry in _ordered(model) if entry.pk not in entry_ids]
    _renumber(sorted_entries + rest)


def _entries(model: ProductList, entry_ids: list[int]) -> list[Entry]:
    """Return the entries with the given ids in this order; raises ``InvalidIds`` when one does not exist."""
    by_id = model.objects.in_bulk(entry_ids)
    missing = [id_ for id_ in entry_ids if id_ not in by_id]
    if missing:
        raise InvalidIds(f"Unknown entries: {missing}")
    return [by_id[id_] for id_ in entry_ids]


def _ordered(model: ProductList) -> list[Entry]:
    return list(model.objects.order_by("position", "pk"))


def _renumber(entries: list[Entry]) -> None:
    for index, entry in enumerate(entries):
        entry.position = (index + 1) * 10
        entry.save()
