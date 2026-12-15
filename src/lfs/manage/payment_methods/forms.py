# django imports
from django.forms import ModelForm

# lfs imports
from lfs.core.widgets.image import LFSImageInput
from lfs.manage.method_prices import MethodPriceForm
from lfs.payment.models import PaymentMethod, PaymentMethodPrice


class PaymentMethodForm(ModelForm):
    """Form to edit a payment method."""

    def __init__(self, *args, **kwargs):
        super(PaymentMethodForm, self).__init__(*args, **kwargs)
        self.fields["image"].widget = LFSImageInput()

    class Meta:
        model = PaymentMethod
        exclude = ("deletable", "priority")


class PaymentMethodAddForm(ModelForm):
    """Form to add a payment method."""

    class Meta:
        model = PaymentMethod
        fields = ("name",)


class PaymentMethodPriceForm(MethodPriceForm):
    """The price and priority of a payment method's price, a row of its Prices tab."""

    class Meta(MethodPriceForm.Meta):
        model = PaymentMethodPrice
