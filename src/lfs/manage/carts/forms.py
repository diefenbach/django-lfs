from django import forms
from django.utils.translation import pgettext_lazy


class CartFilterForm(forms.Form):
    """Form for filtering carts by their customer's name and the day they were last modified."""

    name = forms.CharField(
        label=pgettext_lazy("manage", "Name"),
        required=False,
        max_length=100,
        widget=forms.TextInput(
            attrs={"class": "form-control form-control-sm", "placeholder": pgettext_lazy("manage", "Filter by name...")}
        ),
    )

    start = forms.DateField(
        label=pgettext_lazy("manage", "Modified from"),
        required=False,
        widget=forms.DateInput(
            attrs={
                "class": "form-control form-control-sm dateinput",
                "placeholder": pgettext_lazy("manage", "Modified from"),
            }
        ),
    )
    end = forms.DateField(
        label=pgettext_lazy("manage", "Modified until"),
        required=False,
        widget=forms.DateInput(
            attrs={
                "class": "form-control form-control-sm dateinput",
                "placeholder": pgettext_lazy("manage", "Modified until"),
            }
        ),
    )
