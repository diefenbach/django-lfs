from django import forms
from django.utils.translation import gettext_lazy as _


class CartFilterForm(forms.Form):
    """Form for filtering carts by the day they were last modified."""

    start = forms.DateField(
        label=_("Modified from"),
        required=False,
        widget=forms.DateInput(
            attrs={"class": "form-control form-control-sm dateinput", "placeholder": _("Modified from")}
        ),
    )
    end = forms.DateField(
        label=_("Modified until"),
        required=False,
        widget=forms.DateInput(
            attrs={"class": "form-control form-control-sm dateinput", "placeholder": _("Modified until")}
        ),
    )
