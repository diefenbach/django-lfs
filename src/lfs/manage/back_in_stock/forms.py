"""The filter of the back-in-stock list in the management."""

from django import forms
from django.utils.translation import pgettext_lazy

# The states a notification can be in, for the filter.
STATUS_CHOICES = [
    ("", pgettext_lazy("manage", "All")),
    ("waiting", pgettext_lazy("manage", "Waiting")),
    ("unconfirmed", pgettext_lazy("manage", "Unconfirmed")),
    ("notified", pgettext_lazy("back-in-stock state", "Notified")),
]


class BackInStockFilterForm(forms.Form):
    """Filters the notifications by a search in the product name and e-mail address and by their state."""

    search = forms.CharField(
        label=pgettext_lazy("manage", "Search"),
        max_length=100,
        required=False,
        widget=forms.TextInput(
            attrs={
                "class": "form-control form-control-sm",
                "placeholder": pgettext_lazy("manage", "Product or e-mail..."),
            }
        ),
    )
    status = forms.ChoiceField(
        label=pgettext_lazy("manage", "Status"),
        choices=STATUS_CHOICES,
        required=False,
        widget=forms.Select(attrs={"class": "form-select form-select-sm"}),
    )
