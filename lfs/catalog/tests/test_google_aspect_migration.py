"""The data migration that sets the Google aspect of existing properties from their titles, by the keywords LFS
matched in every request before the field existed, so a shop's structured data stays as it was."""

import importlib

import pytest
from django.apps import apps

from lfs.catalog.models import Property

pytestmark = pytest.mark.django_db

prefill_google_aspects = importlib.import_module(
    "lfs.catalog.migrations.0021_prefill_property_google_aspect"
).prefill_google_aspects


@pytest.mark.parametrize(
    ("title", "aspect"),
    [
        ("Länge", "size"),
        ("Höhe in cm", "size"),
        ("Zaunhöhe", "size"),
        ("Scheerer Marwede Größe", "size"),
        ("Größe B x H", "size"),
        ("Abmessung (B x H)", "size"),
        ("Abmessungen", "size"),
        ("Farbe", "color"),
        ("Scheerer Lasur + unbehandelt 2022", "color"),
        ("Holzart", "material"),
        ("DIN Richtung", ""),
        ("Ausführung", ""),
    ],
)
def test_sets_the_aspect_from_the_title(title, aspect):
    prop = Property.objects.create(name=f"Intern {title}", title=title)

    prefill_google_aspects(apps, None)

    assert Property.objects.get(pk=prop.pk).google_aspect == aspect


def test_keeps_an_aspect_that_is_set_already():
    prop = Property.objects.create(name="Länge", title="Länge", google_aspect="pattern")

    prefill_google_aspects(apps, None)

    assert Property.objects.get(pk=prop.pk).google_aspect == "pattern"
