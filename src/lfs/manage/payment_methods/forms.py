"""Forms to add and edit a payment method in the management."""

from django.forms import ModelForm
from django.utils.translation import pgettext_lazy

from lfs.core.widgets.image import LFSImageInput
from lfs.manage.method_prices import MethodPriceForm
from lfs.payment.models import PaymentMethod, PaymentMethodPrice


LABELS = {
    "active": pgettext_lazy("manage", "Active"),
    "name": pgettext_lazy("manage", "Name"),
    "description": pgettext_lazy("manage", "Description"),
    "note": pgettext_lazy("manage", "Note"),
    "image": pgettext_lazy("manage", "Image"),
    "tax": pgettext_lazy("manage", "Tax"),
    "price": pgettext_lazy("manage", "Price"),
    "module": pgettext_lazy("manage", "Module"),
    "type": pgettext_lazy("manage", "Type"),
}


class PaymentMethodForm(ModelForm):
    """Form to edit a payment method."""

    def __init__(self, *args, **kwargs):
        super(PaymentMethodForm, self).__init__(*args, **kwargs)
        self.fields["image"].widget = LFSImageInput()

    class Meta:
        model = PaymentMethod
        exclude = ("deletable", "priority")
        labels = LABELS


class PaymentMethodAddForm(ModelForm):
    """Form to add a payment method."""

    class Meta:
        model = PaymentMethod
        fields = ("name",)
        labels = LABELS


class PaymentMethodPriceForm(MethodPriceForm):
    """The price and priority of a payment method's price, a row of its Prices tab."""

    class Meta(MethodPriceForm.Meta):
        model = PaymentMethodPrice
