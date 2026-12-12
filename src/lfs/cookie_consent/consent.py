"""What the shop needs consent for: the declarations of the installed apps and the setting ``LFS_COOKIE_CONSENT``.

An app declares each provider that needs consent on its AppConfig::

    class LfsGtmConfig(AppConfig):
        lfs_consent = [{"category": "analytics", "name": "Google Tag Manager"}]

``category`` is ``"analytics"`` or ``"advertising"``, the two categories of the settings dialog; ``name`` is shown to
the visitor under that category.
"""

from typing import TypedDict

from django.apps import apps

from lfs.settings import lfs_setting

CATEGORIES = ("analytics", "advertising")


class ConsentNeed(TypedDict):
    """A provider that needs the visitor's consent, as an app declares it in ``lfs_consent``."""

    category: str
    name: str


def declared_needs() -> list[ConsentNeed]:
    """Return the consent needs the installed apps declare, in the order of INSTALLED_APPS."""
    return [need for config in apps.get_app_configs() for need in getattr(config, "lfs_consent", [])]


def consent_needed() -> bool:
    """Return whether the shop asks for consent: an installed app declares a need, or ``LFS_COOKIE_CONSENT`` is True
    because the shop loads scripts of its own that need it."""
    return bool(lfs_setting("LFS_COOKIE_CONSENT")) or bool(declared_needs())


def providers_by_category() -> dict[str, list[str]]:
    """Return the names of the declared providers for each category the settings dialog offers.

    A category appears when an app declares a provider for it. With ``LFS_COOKIE_CONSENT`` both appear, as LFS cannot
    know which category the shop's own scripts need.
    """
    offered: dict[str, list[str]] = {}
    if lfs_setting("LFS_COOKIE_CONSENT"):
        offered = {category: [] for category in CATEGORIES}
    for need in declared_needs():
        offered.setdefault(need["category"], []).append(need["name"])
    return {category: offered[category] for category in CATEGORIES if category in offered}
