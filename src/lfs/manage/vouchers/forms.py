from django import forms
from django.utils.translation import pgettext_lazy

from lfs.manage.utils import EMPTY
from lfs.tax.models import Tax
from lfs.voucher.models import VoucherGroup
from lfs.voucher.models import VoucherOptions
from lfs.voucher.settings import KIND_OF_CHOICES


# Forms
class VoucherOptionsForm(forms.ModelForm):
    """Form to manage voucher options."""

    class Meta:
        model = VoucherOptions
        exclude = ()
        labels = {
            "number_prefix": pgettext_lazy("manage", "Number prefix"),
            "number_suffix": pgettext_lazy("manage", "Number suffix"),
            "number_length": pgettext_lazy("manage", "Number length"),
            "number_letters": pgettext_lazy("manage", "Number letters"),
        }


class VoucherGroupAddForm(forms.ModelForm):
    """Form to add a VoucherGroup."""

    class Meta:
        model = VoucherGroup
        fields = ("name",)
        labels = {"name": pgettext_lazy("manage", "Name")}


class VoucherGroupForm(forms.ModelForm):
    """Form to add a VoucherGroup."""

    class Meta:
        model = VoucherGroup
        fields = ("name", "position")
        labels = {"name": pgettext_lazy("manage", "Name"), "position": pgettext_lazy("manage", "Position")}


class VoucherForm(forms.Form):
    """Form to add a Voucher."""

    amount = forms.IntegerField(
        label=pgettext_lazy("manage", "Quantity"),
        required=True,
        help_text=pgettext_lazy("manage", "Number of vouchers to create"),
    )
    value = forms.DecimalField(label=pgettext_lazy("manage", "Value"), required=True, max_digits=12, decimal_places=2)
    start_date = forms.DateField(label=pgettext_lazy("manage", "Start date"), required=True)
    end_date = forms.DateField(label=pgettext_lazy("manage", "End date"), required=True)
    kind_of = forms.ChoiceField(label=pgettext_lazy("manage", "Type"), choices=KIND_OF_CHOICES, required=True)
    effective_from = forms.DecimalField(
        label=pgettext_lazy("manage", "Effective from"),
        required=True,
        max_digits=12,
        decimal_places=2,
        help_text=pgettext_lazy("manage", "Minimum cart price from which the vouchers are valid"),
    )
    tax = forms.ChoiceField(label=pgettext_lazy("manage", "Tax"), required=False)
    limit = forms.IntegerField(
        label=pgettext_lazy("manage", "Limit"),
        initial=1,
        required=True,
        help_text=pgettext_lazy("manage", "How many times the voucher can be used; 0 for unlimited."),
    )
    sums_up = forms.BooleanField(
        label=pgettext_lazy("manage", "Sums up"),
        initial=True,
        required=False,
        help_text=pgettext_lazy("manage", "Determines if voucher can be summed up with other discounts"),
    )

    def __init__(self, *args, **kwargs):
        super(VoucherForm, self).__init__(*args, **kwargs)

        taxes = [("", EMPTY)]
        taxes.extend([(t.id, str(t)) for t in Tax.objects.all()])
        self.fields["tax"].choices = taxes
        self.fields["start_date"].widget.attrs = {"class": "date-picker"}
        self.fields["end_date"].widget.attrs = {"class": "date-picker"}
