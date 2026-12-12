"""Set the Google attribute of existing properties from their titles, by the keywords LFS matched in every request
before the field existed (plus "abmessung" for size), so a shop's structured data stays as it was. Properties with an
attribute set already keep it."""

from django.db import migrations

# The keywords up to django-lfs 1.14, matched in the lowercased title; the first aspect that matches wins.
KEYWORDS = (
    ("size", ("länge", "höhe", "größe", "breite", "stärke", "dicke", "format", "maß", "abmessung")),
    ("color", ("farbe", "lasur")),
    ("material", ("holzart", "material")),
)


def _aspect(title: str) -> str:
    """Return the aspect whose keywords the title contains, or "" for none."""
    lowered = title.lower()
    for aspect, keywords in KEYWORDS:
        if any(keyword in lowered for keyword in keywords):
            return aspect
    return ""


def prefill_google_aspects(apps, schema_editor) -> None:
    """Set the Google attribute of every property without one from its title."""
    Property = apps.get_model("catalog", "Property")
    for prop in Property.objects.filter(google_aspect=""):
        aspect = _aspect(prop.title)
        if aspect:
            Property.objects.filter(pk=prop.pk).update(google_aspect=aspect)


class Migration(migrations.Migration):
    dependencies = [
        ("catalog", "0021_property_google_aspect"),
    ]

    operations = [
        migrations.RunPython(prefill_google_aspects, migrations.RunPython.noop),
    ]
