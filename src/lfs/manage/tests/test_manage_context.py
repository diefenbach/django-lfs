"""The management's texts carry the translation context "manage", so only django-lfs's own catalog translates them.

Apps installed before lfs.core (the shop's theme, Django's admin) have their own catalogs, and Django uses the first
translation it finds. Without the context, the theme's wording for the shop ("Letzte Bestellungen", "Wertung") would
replace the management's wording.
"""

import re
from pathlib import Path

from django.urls import reverse

import lfs.manage

TEMPLATES = Path(lfs.manage.__file__).parent / "templates"


def test_the_dashboard_uses_the_managements_wording_not_the_themes(authenticated_client, settings):
    """The default theme translates "Latest orders" as "Letzte Bestellungen" for the shop."""
    settings.LANGUAGE_CODE = "de"

    content = authenticated_client.get(reverse("lfs_manage_dashboard")).content.decode()

    assert "Neueste Bestellungen" in content
    assert "Letzte Bestellungen" not in content


def test_every_translated_text_in_a_management_template_has_a_context():
    """A new {% translate %} or {% blocktranslate %} without context would let the theme override it again."""
    tag = re.compile(r"\{%\s*(?:trans|translate|blocktrans|blocktranslate)\b(.*?)%\}", re.S)

    missing = []
    for template in TEMPLATES.rglob("*.html"):
        for match in tag.finditer(template.read_text()):
            arguments = match.group(1)
            if "context" not in arguments and not re.match(r"\s+[a-z_.]+\s*$", arguments):
                missing.append(f"{template.relative_to(TEMPLATES)}: {match.group(0)}")

    assert missing == []
