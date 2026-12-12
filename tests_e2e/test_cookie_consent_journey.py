"""A visitor answers the cookie banner: the choice lands in the cookie ``cookie-consent``, scripts of the shop learn
it from the event ``lfs:consent-changed``, and the banner stays away on the next page."""

import json
import re
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest
from django.conf import settings as django_settings
from django.test import override_settings
from playwright.sync_api import Page, expect

BANNER = "#lcc-cookie-banner"
MODAL = "#lcc-cookie-modal"
SHOWN = re.compile(r"\blcc-show\b")

# Collects every lfs:consent-changed event of a page in window.consentEvents, as a provider's script would listen.
LISTEN = (
    "window.consentEvents = [];"
    "document.addEventListener('lfs:consent-changed', (e) => window.consentEvents.push(e.detail));"
)


def consent_cookie(page: Page) -> dict | None:
    """The stored choice, or None before the visitor has answered."""
    for cookie in page.context.cookies():
        if cookie["name"] == "cookie-consent":
            return json.loads(cookie["value"])
    return None


@pytest.fixture
def consent_page(visitor_page: Page, settings) -> Page:
    """A visitor's page in a shop that asks for consent for scripts of its own, listening to the consent event."""
    settings.LFS_COOKIE_CONSENT = True
    visitor_page.add_init_script(LISTEN)
    return visitor_page


@pytest.fixture
def analytics_only_page(visitor_page: Page, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Page]:
    """A visitor's page in a shop with an add-on that declares only an analytics provider."""
    package = tmp_path / "e2e_analytics_addon"
    package.mkdir()
    (package / "__init__.py").write_text("")
    (package / "apps.py").write_text(
        "from django.apps import AppConfig\n\n\nclass Config(AppConfig):\n"
        "    name = 'e2e_analytics_addon'\n"
        "    lfs_consent = [{'category': 'analytics', 'name': 'Matomo'}]\n"
    )
    monkeypatch.syspath_prepend(str(tmp_path))
    monkeypatch.delitem(sys.modules, "e2e_analytics_addon", raising=False)
    with override_settings(INSTALLED_APPS=[*django_settings.INSTALLED_APPS, "e2e_analytics_addon"]):
        yield visitor_page


def test_accepting_analytics_is_stored_announced_and_not_asked_again(consent_page: Page) -> None:
    page = consent_page
    page.goto("/")
    expect(page.locator(BANNER)).to_have_class(SHOWN)
    assert consent_cookie(page) is None

    page.get_by_role("button", name="Settings").click()
    expect(page.locator(MODAL)).to_have_class(SHOWN)
    page.locator("#lcc-analytics-toggle").click()
    page.get_by_role("button", name="Save selection").click()

    expect(page.locator(MODAL)).not_to_have_class(SHOWN)
    expect(page.locator(BANNER)).not_to_have_class(SHOWN)
    stored = consent_cookie(page)
    assert stored is not None
    assert (stored["necessary"], stored["analytics"], stored["advertising"]) == (True, True, False)
    assert page.evaluate("window.consentEvents") == [stored]

    page.reload()

    expect(page.locator(BANNER)).not_to_have_class(SHOWN)
    # On every page the stored choice is announced again, so a provider's script loads with it.
    assert page.evaluate("window.consentEvents") == [stored]


def test_cookie_settings_link_reopens_the_dialog_with_the_stored_choice(consent_page: Page) -> None:
    page = consent_page
    page.goto("/")
    page.get_by_role("button", name="Accept all").click()

    page.get_by_role("link", name="Cookie settings").click()

    expect(page.locator(MODAL)).to_have_class(SHOWN)
    expect(page.locator("#lcc-analytics-toggle")).to_have_class(re.compile(r"\blcc-active\b"))
    expect(page.locator("#lcc-advertising-toggle")).to_have_class(re.compile(r"\blcc-active\b"))


def test_escape_closes_the_settings_without_saving(consent_page: Page) -> None:
    page = consent_page
    page.goto("/")
    page.get_by_role("button", name="Settings").click()
    expect(page.locator(MODAL)).to_have_class(SHOWN)

    page.keyboard.press("Escape")

    expect(page.locator(MODAL)).not_to_have_class(SHOWN)
    expect(page.locator(BANNER)).to_have_class(SHOWN)
    assert consent_cookie(page) is None


def test_accept_all_leaves_a_category_nothing_needs_declined(analytics_only_page: Page) -> None:
    page = analytics_only_page
    page.goto("/")
    expect(page.locator("#lcc-advertising-toggle")).to_have_count(0)

    page.get_by_role("button", name="Accept all").click()

    expect(page.locator(BANNER)).not_to_have_class(SHOWN)
    stored = consent_cookie(page)
    assert stored is not None
    # No decision is stored for advertising, which was not offered: the banner asks for it once the shop offers it.
    assert stored["analytics"] is True
    assert "advertising" not in stored


def test_accept_all_accepts_every_offered_category_without_the_settings_dialog(
    consent_page: Page, settings, tmp_path: Path
) -> None:
    """A shop's own settings dialog (or none) without the switches of the categories: "Accept all" still accepts
    every category the shop offers."""
    (tmp_path / "lfs_cookie_consent").mkdir()
    (tmp_path / "lfs_cookie_consent" / "cookie_modal.html").write_text('<div id="lcc-cookie-modal"></div>')
    settings.TEMPLATES = [{**settings.TEMPLATES[0], "DIRS": [tmp_path]}]
    page = consent_page
    page.goto("/")
    expect(page.locator("#lcc-analytics-toggle")).to_have_count(0)

    page.get_by_role("button", name="Accept all").click()

    expect(page.locator(BANNER)).not_to_have_class(SHOWN)
    stored = consent_cookie(page)
    assert stored is not None
    assert (stored["analytics"], stored["advertising"]) == (True, True)
    assert page.evaluate("window.consentEvents") == [stored]


def test_script_loaded_twice_announces_the_choice_once(consent_page: Page, settings, tmp_path: Path) -> None:
    """A shop's template that still loads the script, as lfs-cookie-consent asked for, next to the theme's."""
    (tmp_path / "lfs" / "shop").mkdir(parents=True)
    (tmp_path / "lfs" / "shop" / "shop.html").write_text(
        '{% extends "lfs/base.html" %}{% load static %}{% block scripts %}'
        "<script defer src=\"{% static 'lfs_cookie_consent/lfs_cookie_consent.js' %}\"></script>{% endblock %}"
    )
    settings.TEMPLATES = [{**settings.TEMPLATES[0], "DIRS": [tmp_path]}]
    page = consent_page
    errors: list[str] = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto("/")
    assert page.locator("script[src$='lfs_cookie_consent.js']").count() == 2

    page.get_by_role("button", name="Accept all").click()

    expect(page.locator(BANNER)).not_to_have_class(SHOWN)
    assert len(page.evaluate("window.consentEvents")) == 1
    # Declaring the script's class a second time would fail and land in the shop's error reports.
    assert errors == []


def focus_in_dialog(page: Page) -> bool:
    """Whether the keyboard focus is inside the settings dialog."""
    return page.evaluate("document.querySelector('#lcc-cookie-modal').contains(document.activeElement)")


def test_keyboard_only_visitor_allows_analytics_in_the_settings(consent_page: Page) -> None:
    page = consent_page
    page.goto("/")
    page.get_by_role("button", name="Settings").focus()

    page.keyboard.press("Enter")

    expect(page.locator(MODAL)).to_have_class(SHOWN)
    analytics = page.get_by_role("switch", name="Analytics and statistics")
    expect(analytics).to_be_focused()
    expect(analytics).not_to_be_checked()
    expect(page.get_by_role("switch", name="Technically necessary")).to_be_checked()
    expect(page.get_by_role("switch", name="Technically necessary")).to_be_disabled()

    page.keyboard.press("Space")
    expect(analytics).to_be_checked()
    page.keyboard.press("Tab")
    advertising = page.get_by_role("switch", name="Advertising and marketing")
    expect(advertising).to_be_focused()
    page.keyboard.press("Enter")
    expect(advertising).to_be_checked()
    page.keyboard.press("Enter")
    expect(advertising).not_to_be_checked()
    page.keyboard.press("Tab")
    page.keyboard.press("Tab")
    expect(page.get_by_role("button", name="Save selection")).to_be_focused()
    page.keyboard.press("Enter")

    expect(page.locator(MODAL)).not_to_have_class(SHOWN)
    stored = consent_cookie(page)
    assert stored is not None
    assert (stored["analytics"], stored["advertising"]) == (True, False)


def test_tab_stays_in_the_settings_and_escape_returns_to_the_footer_link(consent_page: Page) -> None:
    page = consent_page
    page.goto("/")
    page.get_by_role("button", name="Accept all").click()
    link = page.get_by_role("link", name="Cookie settings")
    link.focus()

    page.keyboard.press("Enter")

    expect(page.locator(MODAL)).to_have_class(SHOWN)
    expect(page.get_by_role("switch", name="Analytics and statistics")).to_be_focused()
    # Two switches and two buttons: every Tab and Shift+Tab, also past the ends, stays in the dialog.
    for _ in range(7):
        page.keyboard.press("Tab")
        assert focus_in_dialog(page)
    page.keyboard.press("Tab")  # once around: back on the first switch
    expect(page.get_by_role("switch", name="Analytics and statistics")).to_be_focused()
    page.keyboard.press("Shift+Tab")
    expect(page.get_by_role("button", name="Save selection")).to_be_focused()

    page.keyboard.press("Escape")

    expect(page.locator(MODAL)).not_to_have_class(SHOWN)
    expect(link).to_be_focused()
    stored = consent_cookie(page)
    assert stored is not None
    assert (stored["analytics"], stored["advertising"]) == (True, True)


def store_choice(page: Page, value: str) -> None:
    """Give the visitor a stored cookie ``cookie-consent`` with ``value``, as an earlier visit (or version) left it."""
    page.context.add_cookies([{"name": "cookie-consent", "value": value, "url": page.url}])


def test_visitor_is_asked_again_for_a_category_the_shop_offers_later(analytics_only_page: Page, settings) -> None:
    """The stored choice counts only for the categories offered when the visitor decided: a category added later
    brings the banner back, with the earlier decision kept in the dialog and announced meanwhile."""
    page = analytics_only_page
    page.add_init_script(LISTEN)
    page.goto("/")
    page.get_by_role("button", name="Accept all").click()
    expect(page.locator(BANNER)).not_to_have_class(SHOWN)

    settings.LFS_COOKIE_CONSENT = True  # the shop now also offers advertising
    page.reload()

    expect(page.locator(BANNER)).to_have_class(SHOWN)
    assert page.evaluate("window.consentEvents") == [
        {"necessary": True, "analytics": True, "advertising": False, "timestamp": consent_cookie(page)["timestamp"]}
    ]
    page.get_by_role("button", name="Settings").click()
    expect(page.get_by_role("switch", name="Analytics and statistics")).to_be_checked()
    expect(page.get_by_role("switch", name="Advertising and marketing")).not_to_be_checked()

    page.get_by_role("switch", name="Advertising and marketing").click()
    page.get_by_role("button", name="Save selection").click()
    page.reload()

    expect(page.locator(BANNER)).not_to_have_class(SHOWN)
    stored = consent_cookie(page)
    assert stored is not None
    assert (stored["analytics"], stored["advertising"]) == (True, True)


def test_choice_stored_by_an_earlier_version_still_counts(consent_page: Page) -> None:
    """Guard for the update: the cookie of earlier versions names a decision for both categories, so a visitor of a
    shop whose offer has not changed is not asked again."""
    page = consent_page
    page.goto("/")
    store_choice(page, '{"necessary":true,"analytics":true,"advertising":false,"timestamp":1765000000000}')

    page.reload()

    expect(page.locator(BANNER)).not_to_have_class(SHOWN)
    assert page.evaluate("window.consentEvents") == [
        {"necessary": True, "analytics": True, "advertising": False, "timestamp": 1765000000000}
    ]


def test_script_loaded_late_reads_the_stored_choice(consent_page: Page) -> None:
    """A script that starts listening after the page has loaded (async, injected by a tag manager) missed the event,
    and reads the choice from window.lfsConsent instead."""
    page = consent_page
    page.goto("/")
    page.get_by_role("button", name="Settings").click()
    page.get_by_role("switch", name="Analytics and statistics").click()
    page.get_by_role("button", name="Save selection").click()
    stored = consent_cookie(page)
    assert page.evaluate("window.lfsConsent") == stored

    page.reload()
    page.wait_for_load_state("load")

    assert page.evaluate("window.lfsConsent") == stored
    assert page.evaluate("window.consentEvents") == [stored]


def test_no_choice_reads_as_null(consent_page: Page) -> None:
    page = consent_page
    page.goto("/")
    expect(page.locator(BANNER)).to_have_class(SHOWN)

    assert page.evaluate("window.lfsConsent === null")


@pytest.mark.parametrize("value", ["1", "{broken", '{"analytics":"yes","advertising":false}'])
def test_unreadable_choice_is_reported_and_asked_again(consent_page: Page, value: str) -> None:
    page = consent_page
    page.goto("/")
    store_choice(page, value)
    errors: list[str] = []
    page.on("console", lambda message: message.type == "error" and errors.append(message.text))

    page.reload()

    expect(page.locator(BANNER)).to_have_class(SHOWN)
    assert page.evaluate("window.consentEvents") == []
    assert any("cookie-consent" in error for error in errors)


def test_cancel_discards_switches_a_first_time_visitor_clicked(consent_page: Page) -> None:
    page = consent_page
    page.goto("/")
    page.get_by_role("button", name="Settings").click()
    analytics = page.get_by_role("switch", name="Analytics and statistics")
    analytics.click()
    expect(analytics).to_be_checked()

    page.get_by_role("button", name="Cancel").click()
    page.get_by_role("button", name="Settings").click()

    expect(analytics).not_to_be_checked()
    assert consent_cookie(page) is None
