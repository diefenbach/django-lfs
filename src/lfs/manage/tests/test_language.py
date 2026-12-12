"""The management tells the browser and its widgets (TinyMCE, the date picker) which language is active, so a German
shop gets a German editor and an English shop an English date picker."""

import re

import pytest
from django.urls import reverse

pytestmark = pytest.mark.django_db


# Not English: before, the pages declared English whatever the language, so English would pass without the change.
@pytest.mark.parametrize("language", ["de", "fr"])
def test_pages_declare_the_active_language(manager, settings, language: str) -> None:
    settings.LANGUAGE_CODE = language

    html = manager.get(reverse("lfs_manage_static_blocks"), follow=True).content.decode()

    assert re.search(rf'<html[^>]* xml:lang="{language}" lang="{language}"[ >]', html)
