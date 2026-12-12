"""The default order number generator of LFS."""

import logging

from django import forms
from django.db import models, transaction
from django.utils.translation import gettext_lazy as _

from lfs.plugins import OrderNumberGenerator as Base

logger = logging.getLogger(__name__)


class OrderNumberGenerator(Base):
    """
    Generates order numbers and saves the last one.

    **Attributes:**

    last
        The last stored/returned order number.

    format
        The format of the integer part of the order number.
    """

    last = models.IntegerField(_("Last Order Number"), default=0)
    format = models.CharField(_("Format"), blank=True, max_length=20)

    def get_next(self, formatted: bool = True) -> str | int:
        """Returns the next order number.

        Reads and increments the stored number under a row lock, so concurrent checkouts never get the same number.

        **Parameters:**

        formatted
            If True the number will be returned within the stored format. A stored format that cannot format the
            number is logged as an error and the plain number is returned, so checkouts keep working.
        """
        with transaction.atomic():
            locked = type(self).objects.select_for_update().get(pk=self.pk)
            self.last = locked.last + 1
            self.save(update_fields=["last"])
        if formatted and self.format:
            try:
                return self.format % self.last
            except (TypeError, ValueError, KeyError, OverflowError):
                logger.exception(
                    "Order number format %r cannot format %d; the order gets the plain number.", self.format, self.last
                )
        return self.last

    def get_form(self, **kwargs) -> forms.ModelForm:
        """Return the form of the order numbers tab, which keeps numbers issued meanwhile and checks the format."""
        from lfs.order_numbers.forms import OrderNumberGeneratorForm

        return OrderNumberGeneratorForm(**kwargs)
