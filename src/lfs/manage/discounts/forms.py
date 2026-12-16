"""Form to add and edit a discount in the management."""

from django.forms import ModelForm
from django.utils.translation import pgettext_lazy

from lfs.discounts.models import Discount


class DiscountForm(ModelForm):
    """
    Form to manage discount data.
    """

    class Meta:
        model = Discount
        fields = ("name", "active", "value", "type", "tax", "sku", "sums_up")
        labels = {
            "name": pgettext_lazy("manage", "Name"),
            "active": pgettext_lazy("manage", "Active"),
            "value": pgettext_lazy("manage", "Value"),
            "type": pgettext_lazy("manage", "Type"),
            "tax": pgettext_lazy("manage", "Tax"),
            "sku": pgettext_lazy("manage", "SKU"),
            "sums_up": pgettext_lazy("manage", "Sums up"),
        }
        help_texts = {"sums_up": pgettext_lazy("manage", "Sums up with other discounts and vouchers.")}
