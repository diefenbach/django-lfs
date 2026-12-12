"""App configuration of the cookie consent banner."""

from django.apps import AppConfig
from django.utils.translation import gettext_lazy as _


class CookieConsentConfig(AppConfig):
    """The cookie consent banner, its settings dialog and the system checks for the add-ons' consent declarations."""

    name = "lfs.cookie_consent"
    verbose_name = _("Cookie consent")

    def ready(self) -> None:
        """Register the system checks."""
        from lfs.cookie_consent import checks  # noqa: F401 - registers the checks
