"""The shop's units (lfs.catalog.units): saving the list as the Units tab sends it renames the units in the products
that use them, refuses to delete a unit in use, and rejects names that are empty, too long or listed twice."""

import pytest

from lfs.catalog.models import Product, Unit
from lfs.catalog.units import UnitRow, UnitsError, products_using, save_units, unit_names
from lfs.core.signals import product_changed

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("shop")]


@pytest.fixture(autouse=True)
def no_units():
    """Start without units: the test database was migrated, so it has the units seeded from the test settings."""
    Unit.objects.all().delete()


UNIT_FIELDS = ("price_unit", "unit", "packing_unit_unit", "base_price_unit")


def units(*names: str) -> list[Unit]:
    """Store ``names`` as the shop's units, in this order."""
    return [Unit.objects.create(name=name, position=(i + 1) * 10) for i, name in enumerate(names)]


def product(slug: str, **fields: str) -> Product:
    return Product.objects.create(name=slug, slug=slug, **fields)


def keep(unit: Unit, name: str | None = None) -> UnitRow:
    return UnitRow(id=unit.pk, name=unit.name if name is None else name)


def test_units_are_listed_by_position():
    Unit.objects.create(name="qm", position=20)
    Unit.objects.create(name="Stück", position=10)

    assert unit_names() == ["Stück", "qm"]


def test_saving_stores_the_units_in_the_order_sent_and_adds_new_ones_where_they_are():
    piece, package = units("Stück", "Paket")

    save_units([keep(package), UnitRow(id=None, name=" lfm "), keep(piece)])

    assert unit_names() == ["Paket", "lfm", "Stück"]


def test_renaming_a_unit_renames_it_in_all_four_fields_of_the_products_that_use_it():
    (package,) = units("Paket(e)")
    used = product(
        "used", price_unit="Paket(e)", unit="Paket(e)", packing_unit_unit="Paket(e)", base_price_unit="Paket(e)"
    )
    other = product("other", price_unit="qm", unit="qm", packing_unit_unit="qm", base_price_unit="qm")

    save_units([keep(package, "Paket")])

    used.refresh_from_db()
    other.refresh_from_db()
    assert [getattr(used, field) for field in UNIT_FIELDS] == ["Paket"] * 4
    assert [getattr(other, field) for field in UNIT_FIELDS] == ["qm"] * 4
    assert unit_names() == ["Paket"]


def test_swapping_two_names_swaps_them_in_the_products_too():
    a, b = units("a", "b")
    with_a = product("with-a", unit="a", price_unit="b")

    save_units([keep(a, "b"), keep(b, "a")])

    with_a.refresh_from_db()
    assert (with_a.unit, with_a.price_unit) == ("b", "a")
    assert unit_names() == ["b", "a"]


def test_renaming_tells_the_caches_about_each_product_that_changed():
    (package,) = units("Paket(e)")
    used = product("used", base_price_unit="Paket(e)")
    product("other", unit="qm")
    changed = []

    def receiver(sender, **kwargs):
        changed.append(sender.pk)

    product_changed.connect(receiver)
    try:
        save_units([keep(package, "Paket")])
    finally:
        product_changed.disconnect(receiver)

    assert changed == [used.pk]


def test_deleting_an_unused_unit_removes_it():
    piece, package = units("Stück", "Paket")

    save_units([keep(piece), UnitRow(id=package.pk, name="Paket", remove=True)])

    assert unit_names() == ["Stück"]


def test_deleting_a_unit_in_use_is_refused_with_the_number_of_products_and_nothing_is_saved():
    piece, package = units("Stück", "Paket")
    product("a", unit="Paket")
    product("b", packing_unit_unit="Paket", base_price_unit="Paket")

    with pytest.raises(UnitsError) as error:
        save_units([keep(piece, "Stk."), UnitRow(id=package.pk, name="Paket", remove=True)])

    assert str(error.value) == "The unit “Paket” is used by 2 products and cannot be deleted."
    assert unit_names() == ["Stück", "Paket"]


def test_products_using_counts_each_product_once():
    product("a", unit="Paket", price_unit="Paket")
    product("b", base_price_unit="Paket")
    product("c", unit="qm")

    assert products_using("Paket").count() == 2


@pytest.mark.parametrize(
    "rows, message",
    [
        ([UnitRow(id=None, name="Paket")], "The unit “Paket” is listed twice."),
        ([UnitRow(id=None, name="  ")], "A unit needs a name."),
        ([UnitRow(id=None, name="x" * 21)], "A unit’s name can have at most 20 characters."),
    ],
)
def test_invalid_names_are_rejected_and_nothing_is_saved(rows, message):
    (package,) = units("Paket")

    with pytest.raises(UnitsError) as error:
        save_units([keep(package, "Paket"), *rows])

    assert str(error.value) == message
    assert unit_names() == ["Paket"]


def test_a_rename_to_an_existing_name_is_rejected():
    piece, package = units("Stück", "Paket")

    with pytest.raises(UnitsError):
        save_units([keep(piece, "Paket"), keep(package)])

    assert unit_names() == ["Stück", "Paket"]


def test_an_unknown_unit_is_rejected():
    units("Stück")

    with pytest.raises(UnitsError):
        save_units([UnitRow(id=999, name="x")])


def test_units_not_sent_are_kept_after_the_sent_ones():
    piece, package = units("Stück", "Paket")

    save_units([keep(package)])

    assert unit_names() == ["Paket", "Stück"]
