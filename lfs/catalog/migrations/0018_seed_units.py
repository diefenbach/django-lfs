"""Take over the shop's units from its settings once: LFS_UNITS, LFS_PRICE_UNITS, LFS_BASE_PRICE_UNITS and
LFS_PACKING_UNITS, in this order and without duplicates. django-lfs no longer reads these settings; a shop that did not
set them gets the units that were their default. Nothing happens when there are units already."""

from django.conf import settings
from django.db import migrations

SETTINGS = ("LFS_UNITS", "LFS_PRICE_UNITS", "LFS_BASE_PRICE_UNITS", "LFS_PACKING_UNITS")

# The default of all four settings up to django-lfs 1.13.
FORMER_DEFAULT = ["l", "m", "qm", "cm", "lfm", "kg", "pcs."]


def seed_units(apps, schema_editor) -> None:
    """Create a unit for every name in the four settings, unless the shop has units already."""
    Unit = apps.get_model("catalog", "Unit")
    if Unit.objects.exists():
        return
    names: list[str] = []
    for setting in SETTINGS:
        for name in getattr(settings, setting, FORMER_DEFAULT):
            if name not in names:
                names.append(name)
    Unit.objects.bulk_create(Unit(name=name, position=(i + 1) * 10) for i, name in enumerate(names))


class Migration(migrations.Migration):
    dependencies = [
        ("catalog", "0017_unit"),
    ]

    operations = [
        migrations.RunPython(seed_units, migrations.RunPython.noop),
    ]
