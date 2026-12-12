"""The filter of the back-in-stock list in the management."""

from django import forms
from django.utils.translation import gettext_lazy as _
from django.utils.translation import pgettext_lazy

# The states a notification can be in, for the filter.
STATUS_CHOICES = [
    ("", _("All")),
    ("waiting", _("Waiting")),
    ("unconfirmed", _("Unconfirmed")),
    ("notified", pgettext_lazy("back-in-stock state", "Notified")),
]


class BackInStockFilterForm(forms.Form):
    """Filters the notifications by a search in the product name and e-mail address and by their state."""

    search = forms.CharField(
        label=_("Search"),
        max_length=100,
        required=False,
        widget=forms.TextInput(
            attrs={"class": "form-control form-control-sm", "placeholder": _("Product or e-mail...")}
        ),
    )
    status = forms.ChoiceField(
        label=_("Status"),
        choices=STATUS_CHOICES,
        required=False,
        widget=forms.Select(attrs={"class": "form-select form-select-sm"}),
    )
