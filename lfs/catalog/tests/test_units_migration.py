"""The data migration that takes over a shop's units from its settings once (LFS_UNITS, LFS_PRICE_UNITS,
LFS_BASE_PRICE_UNITS, LFS_PACKING_UNITS), so an existing shop keeps its units when the settings are no longer read."""

import importlib

import pytest
from django.apps import apps

from lfs.catalog.models import Product, Unit
from lfs.catalog.units import unit_names

pytestmark = pytest.mark.django_db

SETTINGS = ("LFS_UNITS", "LFS_PRICE_UNITS", "LFS_BASE_PRICE_UNITS", "LFS_PACKING_UNITS")

seed_units = importlib.import_module("lfs.catalog.migrations.0018_seed_units").seed_units


@pytest.fixture(autouse=True)
def no_units():
    """Start without units: the test database was migrated, so it has the units seeded from the test settings."""
    Unit.objects.all().delete()


def test_takes_over_the_four_lists_in_their_order_without_duplicates(settings):
    settings.LFS_UNITS = ["Stück", "Paket"]
    settings.LFS_PRICE_UNITS = ["Paket", "qm"]
    settings.LFS_BASE_PRICE_UNITS = ["qm", "kg"]
    settings.LFS_PACKING_UNITS = ["Paket(e)", "Stück"]

    seed_units(apps, None)

    assert unit_names() == ["Stück", "Paket", "qm", "kg", "Paket(e)"]
    assert list(Unit.objects.values_list("position", flat=True)) == [10, 20, 30, 40, 50]


def test_a_shop_without_the_settings_gets_lfs_former_default_units(settings):
    for name in SETTINGS:
        if hasattr(settings, name):
            delattr(settings, name)

    seed_units(apps, None)

    assert unit_names() == ["l", "m", "qm", "cm", "lfm", "kg", "pcs."]


@pytest.mark.usefixtures("shop")
def test_adds_the_units_products_use_that_are_not_in_the_settings_after_them(settings):
    settings.LFS_UNITS = ["Stück", "Paket"]
    settings.LFS_PRICE_UNITS = settings.LFS_BASE_PRICE_UNITS = settings.LFS_PACKING_UNITS = []
    Product.objects.create(name="a", slug="a", unit="Stück", price_unit="lfm", packing_unit_unit="Paket(e)")
    Product.objects.create(name="b", slug="b", base_price_unit="Gebinde", unit="lfm")

    seed_units(apps, None)

    assert unit_names() == ["Stück", "Paket", "Gebinde", "Paket(e)", "lfm"]


def test_leaves_units_that_are_already_there_alone(settings):
    settings.LFS_UNITS = ["Stück", "Paket"]
    Unit.objects.create(name="Paket", position=10)

    seed_units(apps, None)

    assert unit_names() == ["Paket"]
