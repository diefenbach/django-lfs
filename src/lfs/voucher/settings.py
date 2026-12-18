from django.utils.translation import gettext_lazy as _
from django.utils.translation import pgettext_lazy

ABSOLUTE = 0
PERCENTAGE = 1

KIND_OF_CHOICES = (
    (ABSOLUTE, pgettext_lazy("manage", "Absolute")),
    (PERCENTAGE, pgettext_lazy("manage", "Percentage")),
)

MESSAGES = (
    _("The voucher is valid."),
    _("The voucher is not active."),
    _("The voucher has been already used."),
    _("The voucher is not active yet."),
    _("The voucher is not active any more."),
    _("The voucher is not valid for this cart price."),
    _("The voucher doesn't exist."),
    _("The voucher is reserved at the moment."),
)
