"""Forms to add and edit a shipping method in the management."""

from django.forms import ModelForm
from django.utils.translation import pgettext_lazy

from lfs.core.widgets.image import LFSImageInput
from lfs.manage.method_prices import MethodPriceForm
from lfs.shipping.models import ShippingMethod, ShippingMethodPrice


LABELS = {
    "active": pgettext_lazy("manage", "Active"),
    "name": pgettext_lazy("manage", "Name"),
    "description": pgettext_lazy("manage", "Description"),
    "note": pgettext_lazy("manage", "Note"),
    "image": pgettext_lazy("manage", "Image"),
    "tax": pgettext_lazy("manage", "Tax"),
    "price": pgettext_lazy("manage", "Price"),
    "delivery_time": pgettext_lazy("manage", "Delivery time"),
    "price_calculator": pgettext_lazy("manage", "Price calculator"),
}


class ShippingMethodForm(ModelForm):
    """Form to edit a shipping method."""

    def __init__(self, *args, **kwargs):
        super(ShippingMethodForm, self).__init__(*args, **kwargs)
        self.fields["image"].widget = LFSImageInput()

    class Meta:
        model = ShippingMethod
        exclude = ("deletable", "priority")
        labels = LABELS


class ShippingMethodAddForm(ModelForm):
    """Form to add a shipping method."""

    class Meta:
        model = ShippingMethod
        fields = ("name",)
        labels = LABELS


class ShippingMethodPriceForm(MethodPriceForm):
    """The price and priority of a shipping method's price, a row of its Prices tab."""

    class Meta(MethodPriceForm.Meta):
        model = ShippingMethodPrice
