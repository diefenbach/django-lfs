"""Form to add and edit a customer tax in the management."""

from django.forms import ModelForm
from django.utils.translation import pgettext_lazy

from lfs.customer_tax.models import CustomerTax


class CustomerTaxForm(ModelForm):
    """
    Form to manage customer tax data.
    """

    class Meta:
        model = CustomerTax
        fields = ("rate", "description")
        labels = {"rate": pgettext_lazy("manage", "Rate"), "description": pgettext_lazy("manage", "Description")}
