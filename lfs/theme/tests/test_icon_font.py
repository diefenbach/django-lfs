"""The icon font of the header's buttons is preloaded, from exactly the URL the icon stylesheet loads it from."""

import re
from pathlib import Path
from urllib.parse import urljoin

import pytest
from django.contrib.staticfiles import finders
from django.core.management import call_command

ICON_CSS = "lfs_theme/vendor/bootstrap-icons/bootstrap-icons.min.css"


@pytest.fixture
def shop(db):
    """The LFS shop the pages need."""
    call_command("loaddata", "lfs_shop.xml", verbosity=0)


def test_icon_font_is_preloaded_from_the_url_the_icon_css_loads(client, shop):
    """The font started loading only once the stylesheet was parsed: hamburger, search and cart icons were blank
    for a moment on every page. A preload with another URL (a new icon version changes the query) is fetched twice."""
    html = client.get("/").content.decode()
    [css_href] = re.findall(r'<link rel="stylesheet" href="([^"]*bootstrap-icons\.min\.css)">', html)
    [font_url] = re.findall(r'url\("?([^")]*\.woff2[^")]*)"?\)', Path(finders.find(ICON_CSS)).read_text())
    [preload] = re.findall(r'<link rel="preload" as="font"[^>]*>', html)

    assert re.search(r'\bhref="([^"]+)"', preload).group(1) == urljoin(css_href, font_url)
    assert 'type="font/woff2"' in preload and " crossorigin" in preload
