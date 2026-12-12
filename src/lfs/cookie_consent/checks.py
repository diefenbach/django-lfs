"""System checks: the former add-on lfs-cookie-consent still installed, and invalid ``lfs_consent`` declarations."""

from collections.abc import Sequence
from typing import Any

from django.apps import AppConfig, apps
from django.core import checks

from lfs.cookie_consent.consent import CATEGORIES


@checks.register()
def check_former_add_on(app_configs: Sequence[AppConfig] | None = None, **kwargs: Any) -> list[checks.CheckMessage]:
    """Stop startup when ``lfs_cookie_consent`` is still in INSTALLED_APPS.

    LFS has the banner itself since 1.18. The add-on registers a template tag library of the same name, which shadows
    LFS's and lacks the tag ``cookie_consent_needed``, so every shop page would fail with a TemplateSyntaxError.
    """
    if not apps.is_installed("lfs_cookie_consent"):
        return []
    return [
        checks.Error(
            "The add-on lfs_cookie_consent is still in INSTALLED_APPS, but LFS has the cookie banner itself now.",
            hint="Remove 'lfs_cookie_consent' from INSTALLED_APPS and lfs-cookie-consent from your requirements.",
            id="lfs.cookie_consent.E002",
        )
    ]


@checks.register()
def check_declarations(app_configs: Sequence[AppConfig] | None = None, **kwargs: Any) -> list[checks.CheckMessage]:
    """Report each ``lfs_consent`` entry of an installed app without a name or with an unknown category.

    Such a provider would get no toggle in the settings dialog, so it could never get the visitor's consent.
    """
    errors: list[checks.CheckMessage] = []
    for config in apps.get_app_configs():
        for need in getattr(config, "lfs_consent", []):
            if not isinstance(need, dict) or need.get("category") not in CATEGORIES or not need.get("name"):
                errors.append(
                    checks.Error(
                        f"{config.name}: invalid lfs_consent entry {need!r}.",
                        hint=f"Each entry needs a 'name' and a 'category' out of {', '.join(CATEGORIES)}.",
                        obj=config,
                        id="lfs.cookie_consent.E001",
                    )
                )
    return errors
