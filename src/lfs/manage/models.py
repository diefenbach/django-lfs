"""Settings of the management interface that belong to a single user."""

from django.conf import settings
from django.db import models
from django.utils.translation import pgettext_lazy


class DashboardSettings(models.Model):
    """The dashboard tiles a user sees, in their order.

    ``tiles`` holds the keys of the visible tiles (see ``lfs.manage.dashboard.tiles.TILES``) in the order they are
    shown. A user without a row sees the default tiles. ``low_stock_threshold`` is the highest stock amount the tile
    "Low stock" lists.
    """

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        models.CASCADE,
        related_name="dashboard_settings",
        verbose_name=pgettext_lazy("manage", "User"),
    )
    tiles = models.JSONField(pgettext_lazy("manage", "Tiles"), default=list)
    low_stock_threshold = models.PositiveIntegerField(pgettext_lazy("manage", "Low stock threshold"), default=5)

    class Meta:
        verbose_name = pgettext_lazy("manage", "Dashboard settings")
        verbose_name_plural = pgettext_lazy("manage", "Dashboard settings")

    def __str__(self) -> str:
        return str(self.user)
