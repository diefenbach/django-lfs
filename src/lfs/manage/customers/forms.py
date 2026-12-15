from django import forms
from django.utils.translation import pgettext_lazy


class CustomerFilterForm(forms.Form):
    """Form for filtering customers by name and by the day they registered (guests have no such day)."""

    name = forms.CharField(
        label=pgettext_lazy("manage", "Name"),
        max_length=100,  # Keep reasonable limit for form validation
        required=False,
        widget=forms.TextInput(
            attrs={
                "class": "form-control form-control-sm",
                "placeholder": pgettext_lazy("manage", "Filter by name..."),
            }
        ),
    )

    start = forms.DateField(
        label=pgettext_lazy("manage", "Registered from"),
        required=False,
        widget=forms.DateInput(
            attrs={
                "class": "form-control form-control-sm dateinput",
                "placeholder": pgettext_lazy("manage", "Registered from"),
            }
        ),
    )

    end = forms.DateField(
        label=pgettext_lazy("manage", "Registered until"),
        required=False,
        widget=forms.DateInput(
            attrs={
                "class": "form-control form-control-sm dateinput",
                "placeholder": pgettext_lazy("manage", "Registered until"),
            }
        ),
    )
