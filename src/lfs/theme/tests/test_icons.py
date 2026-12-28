"""The theme's icons: the ``icon`` tag draws a symbol of ``icons.svg``, and every icon the theme uses is in that file."""

import re
from pathlib import Path

import pytest
from django.contrib.staticfiles import finders
from django.core.management import call_command
from django.template import Context, Template

import lfs.theme

THEME = Path(lfs.theme.__file__).parent
SYMBOLS = set(re.findall(r'<symbol id="([^"]+)"', Path(finders.find("lfs_theme/img/icons.svg")).read_text()))


def render(source: str) -> str:
    """Render the template ``source`` with the theme's tags loaded."""
    return Template("{% load lfs_theme_tags %}" + source).render(Context())


def test_icon_draws_the_symbol_hidden_from_screen_readers():
    assert render('{% icon "cart" %}') == (
        '<svg class="icon icon-cart" aria-hidden="true"><use href="/static/lfs_theme/img/icons.svg#cart"></use></svg>'
    )


def test_icon_takes_extra_css_classes():
    assert 'class="icon icon-cart me-1 fs-4"' in render('{% icon "cart" "me-1 fs-4" %}')


def test_every_icon_of_the_templates_and_scripts_is_in_the_sprite():
    """A name without a symbol draws nothing and raises no error, so the button would be empty."""
    templates = "".join(path.read_text() for path in (THEME / "templates").rglob("*.html"))
    scripts = "".join(path.read_text() for path in (THEME / "static/lfs_theme/js").rglob("*.js"))
    used = set(re.findall(r'{% icon "([^"]+)"', templates))
    for call in re.findall(r"(?:createIcon|setIcon)\((.*?)\);?\n", scripts):
        used |= set(re.findall(r"\? '([^']+)' : '([^']+)'", call)[0]) if "?" in call else set()

    assert {"cart", "check", "error", "star-fill"} <= used
    assert used <= SYMBOLS


def test_no_template_uses_the_former_icon_font():
    for path in (THEME / "templates").rglob("*.html"):
        assert not re.search(r"\bbi-[a-z]", path.read_text()), path


@pytest.mark.django_db
def test_the_icons_are_preloaded_from_the_url_the_pages_use(client):
    """Without the preload the header's icons would be blank for a moment on the first page."""
    call_command("loaddata", "lfs_shop.xml", verbosity=0)
    html = client.get("/").content.decode()

    preload = re.search(r'<link rel="preload" as="image"[^>]*href="([^"]+)"', html).group(1)
    assert f'<use href="{preload}#cart">' in html
    assert f'data-icons="{preload}"' in html
