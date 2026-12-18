from django import forms
from django.utils.translation import pgettext_lazy


class ReviewFilterForm(forms.Form):
    """Form for filtering reviews."""

    name = forms.CharField(
        label=pgettext_lazy("manage", "Name"),
        max_length=100,
        required=False,
        widget=forms.TextInput(
            attrs={"class": "form-control form-control-sm", "placeholder": pgettext_lazy("manage", "Filter by name...")}
        ),
    )

    active = forms.ChoiceField(
        label=pgettext_lazy("manage", "Active"),
        choices=[
            ("", pgettext_lazy("manage", "All")),
            ("1", pgettext_lazy("manage", "Active")),
            ("0", pgettext_lazy("manage", "Inactive")),
        ],
        required=False,
        widget=forms.Select(attrs={"class": "form-select form-select-sm"}),
    )


class ReviewStateForm(forms.Form):
    """Form for changing review state."""

    active = forms.ChoiceField(
        label=pgettext_lazy("manage", "Active"),
        choices=[
            ("1", pgettext_lazy("manage", "Yes")),
            ("0", pgettext_lazy("manage", "No")),
        ],
        widget=forms.Select(attrs={"class": "form-select form-select-sm"}),
    )
