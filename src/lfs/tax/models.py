# django imports
from decimal import Decimal

from django.db import models
from django.utils.translation import gettext_lazy as _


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
        return "%s%%" % self.rate

    class Meta:
        app_label = "tax"
