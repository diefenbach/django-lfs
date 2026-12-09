"""Take over the shop's units from its settings once: LFS_UNITS, LFS_PRICE_UNITS, LFS_BASE_PRICE_UNITS and
LFS_PACKING_UNITS, in this order and without duplicates. django-lfs no longer reads these settings; a shop that did not
set them gets the units that were their default. Then every other unit the products use (in any of their four unit
fields) follows, sorted by name, so the list is complete. Nothing happens when there are units already."""

from django.conf import settings
from django.db import migrations

SETTINGS = ("LFS_UNITS", "LFS_PRICE_UNITS", "LFS_BASE_PRICE_UNITS", "LFS_PACKING_UNITS")

# The fields of a product that hold a unit's name.
PRODUCT_FIELDS = ("price_unit", "unit", "base_price_unit", "packing_unit_unit")

# The default of all four settings up to django-lfs 1.13.
FORMER_DEFAULT = ["l", "m", "qm", "cm", "lfm", "kg", "pcs."]


def seed_units(apps, schema_editor) -> None:
    """Create a unit for every name in the four settings and every other unit the products use, unless the shop has
    units already."""
    Unit = apps.get_model("catalog", "Unit")
    if Unit.objects.exists():
        return
    names: list[str] = []
    for setting in SETTINGS:
        for name in getattr(settings, setting, FORMER_DEFAULT):
            if name not in names:
                names.append(name)
    Product = apps.get_model("catalog", "Product")
    used: set[str] = set()
    for field in PRODUCT_FIELDS:
        used.update(Product.objects.exclude(**{field: ""}).values_list(field, flat=True).distinct())
    names += sorted(name for name in used if name.strip() and name not in names)
    Unit.objects.bulk_create(Unit(name=name, position=(i + 1) * 10) for i, name in enumerate(names))


class Migration(migrations.Migration):
    dependencies = [
        ("catalog", "0017_unit"),
    ]

    operations = [
        migrations.RunPython(seed_units, migrations.RunPython.noop),
    ]
