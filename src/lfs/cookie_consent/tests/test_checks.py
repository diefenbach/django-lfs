"""System checks of the cookie consent: a leftover lfs-cookie-consent add-on and invalid consent declarations."""

from collections.abc import Callable

import pytest
from django.conf import settings
from django.core import checks
from django.core.management import call_command
from django.core.management.base import SystemCheckError
from django.test import override_settings


def _ids() -> list[str]:
    return [message.id for message in checks.run_checks()]


def test_no_message_for_a_valid_declaration(make_addon: Callable[..., str]):
    addon = make_addon("addon_valid", 'lfs_consent = [{"category": "advertising", "name": "Google Ads"}]')
    with override_settings(INSTALLED_APPS=[*settings.INSTALLED_APPS, addon]):
        ids = _ids()

    assert not [i for i in ids if i.startswith("lfs.cookie_consent")]


def test_former_add_on_still_installed_stops_startup(make_addon: Callable[..., str]):
    """Its tag library shadows the core's and lacks ``cookie_consent_needed``, so every shop page would fail with 500."""
    addon = make_addon("lfs_cookie_consent")
    with override_settings(INSTALLED_APPS=[*settings.INSTALLED_APPS, addon]):
        messages = [m for m in checks.run_checks() if m.id == "lfs.cookie_consent.E002"]
        with pytest.raises(SystemCheckError) as error:
            call_command("check")

    assert len(messages) == 1
    assert messages[0].level == checks.ERROR
    assert "lfs_cookie_consent" in messages[0].msg
    assert "lfs.cookie_consent.E002" in str(error.value)


def test_error_for_an_unknown_category(make_addon: Callable[..., str]):
    """A typo in the category would show the banner without any toggle for the provider, so it never gets consent."""
    addon = make_addon("addon_typo", 'lfs_consent = [{"category": "analytic", "name": "Matomo"}]')
    with override_settings(INSTALLED_APPS=[*settings.INSTALLED_APPS, addon]):
        messages = [m for m in checks.run_checks() if m.id == "lfs.cookie_consent.E001"]

    assert len(messages) == 1
    assert messages[0].level == checks.ERROR
    assert "addon_typo" in messages[0].msg


def test_error_for_a_declaration_without_a_name(make_addon: Callable[..., str]):
    addon = make_addon("addon_nameless", 'lfs_consent = [{"category": "analytics"}]')
    with override_settings(INSTALLED_APPS=[*settings.INSTALLED_APPS, addon]):
        ids = _ids()

    assert "lfs.cookie_consent.E001" in ids
