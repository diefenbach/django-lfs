from typing import Any

from django import forms
from django.utils.translation import pgettext_lazy

import lfs.order.settings
from lfs.payment.models import PaymentMethod

# The value of the state filter that shows all open orders (lfs.order.settings.OPEN_ORDER_STATES).
OPEN = "open"


class OrderFilterForm(forms.Form):
    """Form for filtering orders by various criteria.

    The states are read when the form is created, so they follow lfs.order.settings (without hidden states).
    """

    name = forms.CharField(
        label=pgettext_lazy("manage", "Name or order number"),
        required=False,
        max_length=100,
        widget=forms.TextInput(
            attrs={
                "class": "form-control form-control-sm",
                "placeholder": pgettext_lazy("manage", "Filter by name or order number..."),
            }
        ),
    )

    state = forms.ChoiceField(
        label=pgettext_lazy("manage", "Order State"),
        required=False,
        choices=[],
        widget=forms.Select(attrs={"class": "form-select form-select-sm"}),
    )

    payment_method = forms.ChoiceField(
        label=pgettext_lazy("manage", "Payment method"),
        required=False,
        choices=[],
        widget=forms.Select(attrs={"class": "form-select form-select-sm"}),
    )

    start = forms.DateField(
        label=pgettext_lazy("manage", "Created from"),
        required=False,
        widget=forms.DateInput(
            attrs={
                "class": "form-control form-control-sm dateinput",
                "placeholder": pgettext_lazy("manage", "Created from"),
            },
        ),
    )

    end = forms.DateField(
        label=pgettext_lazy("manage", "Created until"),
        required=False,
        widget=forms.DateInput(
            attrs={
                "class": "form-control form-control-sm dateinput",
                "placeholder": pgettext_lazy("manage", "Created until"),
            },
        ),
    )

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.fields["state"].choices = [
            ("", pgettext_lazy("manage", "All")),
            (OPEN, pgettext_lazy("manage", "Open orders")),
        ] + list(lfs.order.settings.ORDER_STATES)
        choices = [("", pgettext_lazy("manage", "All"))]
        for pm in PaymentMethod.objects.all().order_by("name"):
            choices.append((str(pm.id), pm.name))
        self.fields["payment_method"].choices = choices
