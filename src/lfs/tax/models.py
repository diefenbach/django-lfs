from decimal import Decimal

# django imports
from django.db import models
from django.utils.translation import gettext_lazy as _

from lfs.core.money import to_decimal


class Tax(models.Model):
    """Represent a tax rate.

    **Attributes**:

    rate
        The tax rate in percent.

    description
        The description of the tax rate.
    """

    rate = models.DecimalField(_("Rate"), max_digits=5, decimal_places=2, default=Decimal("0"))
    description = models.TextField(_("Description"), blank=True)

    def __str__(self):
        """The rate without trailing zeros, as the management's selects show it: "19%", "5.5%"."""
        return "%s%%" % format(to_decimal(self.rate).normalize(), "f")

    class Meta:
        app_label = "tax"
