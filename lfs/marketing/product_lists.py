"""Lists of products that the shop manager picks by hand: topsellers, featured products, a product's accessories
and related products, and the products of a category.

Ordered lists store one entry per product with a position (``save_list``); related products are a set (``save_set``).
The management saves such a list as a whole: the products in their new order, from which entries are added, removed
and renumbered (10, 20, 30, ...). The products of a category are a set too, but the management loads them page by
page, so it saves only the products added and removed (``change_set``); so are the products of a manufacturer, which
are a foreign key of the product (``change_manufacturer``). Ids come from requests: they are checked
first, and ``InvalidIds`` is raised without changing anything when one does not fit. The products to pick from are
offered in the order of the names the shop shows (``by_shown_name``).
"""

from collections import defaultdict
from collections.abc import Callable, Iterable, Mapping
from typing import NamedTuple

from django.db import transaction
from django.db.models import Case, F, Manager, QuerySet, Value, When
from django.db.models.functions import Coalesce, Replace

from lfs.catalog.models import Category, Product, ProductAccessories, ProductPropertyValue, PropertyOption
from lfs.catalog.settings import PROPERTY_VALUE_TYPE_VARIANT, VARIANT
from lfs.manufacturer.models import Manufacturer
from lfs.marketing.models import FeaturedProduct, Topseller

Entry = Topseller | FeaturedProduct | ProductAccessories


def by_shown_name(products: QuerySet[Product]) -> QuerySet[Product]:
    """Order products by the name the shop shows (``Product.get_name``): a variant that takes its parent's name is
    sorted by it, so it stands right after its parent, followed by the other variants in their position. Whether a
    product with variants has an active variant is annotated, so that ``Product.is_active`` needs no query per row."""
    parent_name = Coalesce(F("parent__name"), Value(""))
    shown_name = Case(
        When(sub_type=VARIANT, active_name=False, parent__isnull=False, then=F("parent__name")),
        When(sub_type=VARIANT, then=Replace(F("name"), Value("%P"), parent_name)),
        default=F("name"),
    )
    variant = Case(When(sub_type=VARIANT, then=Value(1)), default=Value(0))
    return (
        products.select_related("parent")
        .annotate(shown_name=shown_name, is_variant_row=variant, has_an_active_variant=Product.active_variant_exists())
        .order_by("shown_name", "is_variant_row", "variant_position", "pk")
    )


class CategoryChoice(NamedTuple):
    """A category to filter the products by, with the names of its parent categories joined by " › "."""

    id: int
    name: str
    path: str


def category_choices() -> list[CategoryChoice]:
    """The categories to filter the products by, each followed by its subcategories, sorted by name on each level.
    Read with one query."""
    children: defaultdict[int | None, list[Category]] = defaultdict(list)
    for category in Category.objects.only("id", "name", "parent_id").order_by("name"):
        children[category.parent_id].append(category)
    choices: list[CategoryChoice] = []

    def add(parent_id: int | None, parents: list[str]) -> None:
        for category in children[parent_id]:
            choices.append(CategoryChoice(category.id, category.name, " › ".join(parents)))
            add(category.id, [*parents, category.name])

    add(None, [])
    return choices


VariantOption = tuple[str, str, str]
"""An option of a variant as shown: the property's title, the value and the property's unit."""


def add_variant_options(products: Iterable[Product]) -> None:
    """Give each variant among the products ``variant_options``, a list of ``VariantOption`` in the order of
    ``Product.get_variant_properties``. They are read for all products at once, with two queries, instead of for each
    variant; options of a select field that no longer exist are left out."""
    variants = {product.pk: product for product in products if product.sub_type == VARIANT}
    for variant in variants.values():
        variant.variant_options = []
    if not variants:
        return
    values = list(
        ProductPropertyValue.objects.filter(product__in=variants, type=PROPERTY_VALUE_TYPE_VARIANT)
        .select_related("property")
        .order_by("property_group__name", "property__position")
    )
    option_ids = {_option_id(value) for value in values if value.property.is_select_field}
    names = dict(PropertyOption.objects.filter(pk__in=option_ids - {None}).values_list("pk", "name"))
    for value in values:
        shown = names.get(_option_id(value)) if value.property.is_select_field else value.value
        if shown is not None:
            variants[value.product_id].variant_options.append((value.property.title, shown, value.property.unit))


def _option_id(value: ProductPropertyValue) -> int | None:
    try:
        return int(float(value.value))
    except ValueError:
        return None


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


def _check_known(product_ids: list[int]) -> None:
    """Raise ``InvalidIds`` when one of the ids is no product."""
    known = set(Product.objects.filter(pk__in=product_ids).values_list("pk", flat=True))
    unknown = [id_ for id_ in product_ids if id_ not in known]
    if unknown:
        raise InvalidIds(f"Unknown products: {unknown}")


@transaction.atomic
def save_list(
    entries: Manager[Entry],
    product_ids: list[int],
    *,
    field: str = "product",
    values: Mapping[int, Mapping[str, object]] | None = None,
    before_delete: Callable[[Entry], object] | None = None,
) -> None:
    """Make the list hold exactly the given products in this order: entries of other products are removed
    (``before_delete`` is called with each first), missing ones are added, and all get the positions 10, 20, 30, ...

    ``entries`` is the manager of the list's entries, e.g. ``Topseller.objects`` or a product's
    ``productaccessories_product``, which creates new entries for that product. ``field`` names the foreign key of an
    entry to its product; ``values`` gives further fields of the entries by product id. Raises ``InvalidIds`` for an
    unknown product."""
    _check_known(product_ids)
    values = values or {}
    stored = {getattr(entry, f"{field}_id"): entry for entry in entries.all()}
    for product_id, entry in stored.items():
        if product_id not in product_ids:
            if before_delete:
                before_delete(entry)
            entry.delete()
    for index, product_id in enumerate(product_ids):
        fields = {"position": (index + 1) * 10, **values.get(product_id, {})}
        entry = stored.get(product_id)
        if entry is None:
            entries.create(**{f"{field}_id": product_id}, **fields)
        else:
            for name, value in fields.items():
                setattr(entry, name, value)
            entry.save()


@transaction.atomic
def save_set(products: Manager[Product], product_ids: list[int]) -> None:
    """Make the many-to-many relation ``products`` (e.g. a product's ``related_products``) hold exactly the given
    products. Raises ``InvalidIds`` for an unknown product."""
    _check_known(product_ids)
    products.set(product_ids)


@transaction.atomic
def change_set(products: Manager[Product], added: list[int], removed: list[int]) -> None:
    """Add the products ``added`` to the many-to-many relation ``products`` (e.g. a category's ``products``) and
    remove those ``removed``; the others stay as they are. Raises ``InvalidIds`` without changing anything for an
    unknown product or one that is both added and removed."""
    both = set(added) & set(removed)
    if both:
        raise InvalidIds(f"Both added and removed: {sorted(both)}")
    _check_known(added + removed)
    products.add(*added)
    products.remove(*removed)


@transaction.atomic
def change_manufacturer(
    manufacturer: Manufacturer, added: list[int], removed: list[int], moves_confirmed: bool
) -> None:
    """Give the products ``added`` the manufacturer, moving them from the one they had, and leave the products
    ``removed`` without one; the other products stay as they are. Each product is saved, which clears the shop's
    caches (also those of the manufacturer a product moved from).

    Raises ``InvalidIds`` without changing anything for an unknown product, a variant to add (the shop shows a variant
    with its product's manufacturer), a product to remove that is not the manufacturer's, one that is both added and
    removed, or a product to add that has another manufacturer while the move is not ``moves_confirmed``."""
    both = set(added) & set(removed)
    if both:
        raise InvalidIds(f"Both added and removed: {sorted(both)}")
    _check_known(added + removed)
    adding = list(Product.objects.filter(pk__in=added))
    variants = [product.pk for product in adding if product.sub_type == VARIANT]
    if variants:
        raise InvalidIds(f"Variants cannot be added: {variants}")
    moved = [product.pk for product in adding if product.manufacturer_id not in (None, manufacturer.pk)]
    if moved and not moves_confirmed:
        raise InvalidIds(f"Moving products from another manufacturer must be confirmed: {moved}")
    removing = list(Product.objects.filter(pk__in=removed, manufacturer=manufacturer))
    if len(removing) != len(removed):
        others = sorted(set(removed) - {product.pk for product in removing})
        raise InvalidIds(f"Not products of the manufacturer: {others}")
    for product in adding:
        product.manufacturer = manufacturer
        product.save()
    for product in removing:
        product.manufacturer = None
        product.save()
