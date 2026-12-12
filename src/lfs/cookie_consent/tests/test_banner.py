"""The cookie banner and its settings dialog on the shop's pages: shown only when something needs consent."""

import re
from collections.abc import Callable
from pathlib import Path

from django.conf import settings
from django.test import override_settings
from django.urls import reverse
from django.utils import translation

BANNER = 'id="lcc-cookie-banner"'
MODAL = 'id="lcc-cookie-modal"'
SCRIPT = "lfs_cookie_consent/lfs_cookie_consent.js"
STYLES = "lfs_cookie_consent/lfs_cookie_consent.css"
SETTINGS_LINK = 'class="cookie-settings-link"'

GTM = 'lfs_consent = [{"category": "analytics", "name": "Google Tag Manager"}]'


def _start_page(client) -> str:
    return client.get(reverse("lfs_shop_view")).content.decode()


def _row(html: str, toggle_id: str) -> str:
    """Return the row of the settings dialog that holds the toggle ``toggle_id``, or "" when there is none."""
    for row in re.split(r'class="lcc-toggle-row"', html)[1:]:
        if f'id="{toggle_id}"' in row:
            return row
    return ""


def test_no_banner_when_nothing_needs_consent(client, shop):
    html = _start_page(client)

    assert BANNER not in html
    assert MODAL not in html
    assert SCRIPT not in html
    assert STYLES not in html
    assert SETTINGS_LINK not in html


def test_no_banner_when_installed_apps_declare_nothing(client, shop, make_addon: Callable[..., str]):
    addon = make_addon("addon_without_consent")
    with override_settings(INSTALLED_APPS=[*settings.INSTALLED_APPS, addon]):
        html = _start_page(client)

    assert BANNER not in html


def test_banner_when_an_installed_app_declares_a_consent_need(client, shop, make_addon: Callable[..., str]):
    addon = make_addon("addon_gtm", GTM)
    with override_settings(INSTALLED_APPS=[*settings.INSTALLED_APPS, addon]):
        html = _start_page(client)

    assert html.count(BANNER) == 1
    assert html.count(MODAL) == 1
    assert SCRIPT in html
    assert STYLES in html
    assert SETTINGS_LINK in html


def test_banner_when_the_shop_needs_consent_for_its_own_scripts(client, shop, settings):
    settings.LFS_COOKIE_CONSENT = True

    html = _start_page(client)

    assert html.count(BANNER) == 1
    assert SCRIPT in html
    # Which of its own scripts need which consent LFS cannot know, so the dialog offers both categories.
    assert _row(html, "lcc-analytics-toggle")
    assert _row(html, "lcc-advertising-toggle")


def test_settings_dialog_lists_the_declared_providers_under_their_category(
    client, shop, make_addon: Callable[..., str]
):
    gtm = make_addon(
        "addon_gtm_both",
        'lfs_consent = [{"category": "analytics", "name": "Google Tag Manager"}, '
        '{"category": "advertising", "name": "Google Ads"}]',
    )
    matomo = make_addon("addon_matomo", 'lfs_consent = [{"category": "analytics", "name": "Matomo"}]')
    with override_settings(INSTALLED_APPS=[*settings.INSTALLED_APPS, gtm, matomo]):
        html = _start_page(client)

    analytics = _row(html, "lcc-analytics-toggle")
    advertising = _row(html, "lcc-advertising-toggle")
    assert "Google Tag Manager" in analytics
    assert "Matomo" in analytics
    assert "Google Ads" not in analytics
    assert "Google Ads" in advertising
    assert "Matomo" not in advertising


def test_settings_dialog_offers_only_categories_something_needs(client, shop, make_addon: Callable[..., str]):
    addon = make_addon("addon_analytics_only", GTM)
    with override_settings(INSTALLED_APPS=[*settings.INSTALLED_APPS, addon]):
        html = _start_page(client)

    assert "Google Tag Manager" in _row(html, "lcc-analytics-toggle")
    assert not _row(html, "lcc-advertising-toggle")


def test_banner_texts_are_translated(client, shop, settings):
    settings.LFS_COOKIE_CONSENT = True

    with translation.override("de"):
        html = _start_page(client)

    assert "Alle akzeptieren" in html
    assert "Cookie-Einstellungen" in html


def test_shop_base_template_that_also_loads_the_banner_shows_it_once(client, shop, settings, tmp_path: Path):
    """A shop's template that still adds the banner (as lfs-cookie-consent's README told) next to the theme's."""
    settings.LFS_COOKIE_CONSENT = True
    (tmp_path / "lfs" / "shop").mkdir(parents=True)
    (tmp_path / "lfs" / "shop" / "shop.html").write_text(
        '{% extends "lfs/base.html" %}{% load static lfs_cookie_consent_tags %}'
        "{% block content %}{% cookie_banner %}{% cookie_modal %}{% endblock %}"
    )
    templates = [{**settings.TEMPLATES[0], "DIRS": [tmp_path]}]

    with override_settings(TEMPLATES=templates):
        html = _start_page(client)

    assert html.count(BANNER) == 1
    assert html.count(MODAL) == 1
