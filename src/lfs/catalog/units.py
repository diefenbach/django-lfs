"""The shop's units: one list (``Unit``) for the four unit fields of a product, managed on the Units tab of the shop
settings.

Products store a unit's name as text, not a reference to the unit, so ``save_units`` renames a unit in the products
that use it as well, and refuses to delete a unit that is still in use.
"""

from dataclasses import dataclass

from django.db import transaction
from django.db.models import Case, CharField, F, Q, QuerySet, Value, When
from django.utils.translation import gettext as _
from django.utils.translation import ngettext

from lfs.catalog.models import Product, Unit
from lfs.core.signals import product_changed

# The fields of a product that hold a unit's name.
UNIT_FIELDS = ("price_unit", "unit", "packing_unit_unit", "base_price_unit")

# The narrowest of the fields above (price_unit, unit); a new or renamed unit has to fit into every one of them.
NAME_MAX_LENGTH = 20


@dataclass(frozen=True)
class UnitRow:
    """A unit as the Units tab sends it: a stored one (``id``) with its name as typed, or a new one (``id`` None).
    ``remove`` marks a stored unit to be deleted."""

    id: int | None
    name: str
    remove: bool = False


class UnitsError(ValueError):
    """Raised when the units sent cannot be saved; nothing has been changed."""


def unit_names() -> list[str]:
    """Return the names of the shop's units in their order."""
    return list(Unit.objects.values_list("name", flat=True))


def products_using(name: str) -> QuerySet[Product]:
    """Return the products (and variants) that have the unit ``name`` in any of their unit fields."""
    query = Q()
    for field in UNIT_FIELDS:
        query |= Q(**{field: name})
    return Product.objects.filter(query)


def save_units(rows: list[UnitRow]) -> None:
    """Store the shop's units as listed in ``rows``: their order becomes the units' positions (units not listed keep
    their names and come last), changed names are stored, new units are added, and units marked ``remove`` are deleted.

    A renamed unit is renamed in all four unit fields of the products that use it, in the same transaction; each of
    these products is then announced with ``product_changed``, which clears its caches. Raises ``UnitsError`` for an
    unknown unit, an empty name, a new or changed name longer than ``NAME_MAX_LENGTH``, a name listed twice, or a unit
    to delete that products still use.
    """
    stored = {unit.pk: unit for unit in Unit.objects.all()}
    kept: list[tuple[Unit | None, str]] = []
    removed: list[Unit] = []
    for row in rows:
        if row.id is not None and row.id not in stored:
            raise UnitsError(_("Unknown unit."))
        unit = stored.pop(row.id) if row.id is not None else None
        if unit is not None and row.remove:
            removed.append(unit)
            continue
        kept.append((unit, _valid_name(row.name, unit)))
    kept += [(unit, unit.name) for unit in stored.values()]

    seen: set[str] = set()
    for _unit, name in kept:
        if name in seen:
            raise UnitsError(_("The unit “%(name)s” is listed twice.") % {"name": name})
        seen.add(name)
    for unit in removed:
        count = products_using(unit.name).count()
        if count:
            raise UnitsError(
                ngettext(
                    "The unit “%(name)s” is used by %(count)d product and cannot be deleted.",
                    "The unit “%(name)s” is used by %(count)d products and cannot be deleted.",
                    count,
                )
                % {"name": unit.name, "count": count}
            )

    renamed = {unit.name: name for unit, name in kept if unit is not None and unit.name != name}
    with transaction.atomic():
        Unit.objects.filter(pk__in=[unit.pk for unit in removed]).delete()
        # Free the old names first, so that units can take each other's names.
        for unit, _name in kept:
            if unit is not None and unit.name in renamed:
                Unit.objects.filter(pk=unit.pk).update(name=f"(renaming {unit.pk})")
        for position, (unit, name) in enumerate(kept, start=1):
            if unit is None:
                Unit.objects.create(name=name, position=position * 10)
            else:
                Unit.objects.filter(pk=unit.pk).update(name=name, position=position * 10)
        changed = _rename_in_products(renamed)

    for product in Product.objects.filter(pk__in=changed):
        product_changed.send(product)


def _valid_name(name: str, unit: Unit | None) -> str:
    """Return ``name`` without surrounding spaces; raise ``UnitsError`` if it is empty, or if it is new or changed
    and too long for a product's unit fields."""
    name = name.strip()
    if not name:
        raise UnitsError(_("A unit needs a name."))
    if len(name) > NAME_MAX_LENGTH and (unit is None or unit.name != name):
        raise UnitsError(_("A unit’s name can have at most %(max)d characters.") % {"max": NAME_MAX_LENGTH})
    return name


def _rename_in_products(renamed: dict[str, str]) -> list[int]:
    """Replace the old names in ``renamed`` by the new ones in the products' unit fields, all at once per field (so
    swapped names do not run into each other); return the ids of the products that changed."""
    if not renamed:
        return []
    changed: set[int] = set()
    for field in UNIT_FIELDS:
        products = Product.objects.filter(**{f"{field}__in": renamed})
        changed.update(products.values_list("pk", flat=True))
        whens = [When(**{field: old}, then=Value(new)) for old, new in renamed.items()]
        products.update(**{field: Case(*whens, default=F(field), output_field=CharField())})
    return sorted(changed)
