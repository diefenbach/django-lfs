"""Settings of the management interface that belong to a single user."""

from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _


class DashboardSettings(models.Model):
    """The dashboard tiles a user sees, in their order.

    ``tiles`` holds the keys of the visible tiles (see ``lfs.manage.dashboard.tiles.TILES``) in the order they are
    shown. A user without a row sees the default tiles. ``low_stock_threshold`` is the highest stock amount the tile
    "Low stock" lists.
    """

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, models.CASCADE, related_name="dashboard_settings", verbose_name=_("User")
    )
    tiles = models.JSONField(_("Tiles"), default=list)
    low_stock_threshold = models.PositiveIntegerField(_("Low stock threshold"), default=5)

    class Meta:
        verbose_name = _("Dashboard settings")
        verbose_name_plural = _("Dashboard settings")

    def __str__(self) -> str:
        return str(self.user)
