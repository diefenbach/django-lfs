from typing import Any

from django import forms
from django.utils.translation import gettext_lazy as _

import lfs.order.settings
from lfs.payment.models import PaymentMethod

# The value of the state filter that shows all open orders (lfs.order.settings.OPEN_ORDER_STATES).
OPEN = "open"


class OrderFilterForm(forms.Form):
    """Form for filtering orders by various criteria.

    The states are read when the form is created, so they follow lfs.order.settings (without hidden states).
    """

    name = forms.CharField(
        label=_("Customer Name"),
        required=False,
        max_length=100,
        widget=forms.TextInput(attrs={"class": "form-control form-control-sm", "placeholder": _("Customer name")}),
    )

    state = forms.ChoiceField(
        label=_("Order State"),
        required=False,
        choices=[],
        widget=forms.Select(attrs={"class": "form-select form-select-sm"}),
    )

    payment_method = forms.ChoiceField(
        label=_("Payment Method"),
        required=False,
        choices=[],
        widget=forms.Select(attrs={"class": "form-select form-select-sm"}),
    )

    start = forms.DateField(
        label=_("Start Date"),
        required=False,
        widget=forms.DateInput(
            attrs={"class": "form-control form-control-sm dateinput", "placeholder": _("Select start date")},
        ),
    )

    end = forms.DateField(
        label=_("End Date"),
        required=False,
        widget=forms.DateInput(
            attrs={"class": "form-control form-control-sm dateinput", "placeholder": _("Select end date")},
        ),
    )

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.fields["state"].choices = [("", _("All States")), (OPEN, _("Open orders"))] + list(
            lfs.order.settings.ORDER_STATES
        )
        choices = [("", _("All Payment Methods"))]
        for pm in PaymentMethod.objects.all().order_by("name"):
            choices.append((str(pm.id), pm.name))
        self.fields["payment_method"].choices = choices
