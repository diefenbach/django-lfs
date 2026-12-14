# python imports
import uuid
from decimal import Decimal

# django imports
from django.db import models
from django.contrib.auth.models import User
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.utils.translation import gettext_lazy as _

# lfs imports
import lfs.payment.utils
import lfs.core.utils
import lfs.catalog.models
from lfs.catalog.models import Product
from lfs.catalog.models import Property
from lfs.catalog.models import PropertyOption
from lfs.catalog.models import DeliveryTimeBase
from lfs.order.settings import ORDER_STATES, SUBMITTED, PAYMENT_FAILED, PAYMENT_FLAGGED
from lfs.shipping.models import ShippingMethod
from lfs.payment.models import PaymentMethod
from lfs.core.fields.settings_choices import SettingsChoicesPositiveSmallIntegerField


def get_unique_id_str():
    return str(uuid.uuid4())


class Order(models.Model):
    """
    An order is created when products have been sold.

    **Attributes:**

    number
        The unique order number of the order, which is the reference for the
        customer.

    voucher_number, voucher_value, voucher_tax
        Storing this information here assures that we have it all time, even
        when the involved voucher will be deleted.

    requested_delivery_date
        A buyer requested delivery date (e.g. for a florist to deliver flowers
        on a specific date)

    pay_link
        A link to re-pay the order (e.g. for PayPal)

    invoice_address_id
        The invoice address of the order (this is not a FK because of circular
        imports).

    shipping_address_id
        The shipping address of the order (this is not a FK because of circular
        imports).

    """

    number = models.CharField(max_length=30)
    # TODO: Keep order for now, when the user is deleted for reporting or similar,
    # can be deleted later by a maintenance script or something else.

    user = models.ForeignKey(User, models.SET_NULL, verbose_name=_("User"), blank=True, null=True)
    session = models.CharField(_("Session"), blank=True, max_length=100)

    created = models.DateTimeField(_("Created"), auto_now_add=True)

    state = SettingsChoicesPositiveSmallIntegerField(_("State"), choices=ORDER_STATES, default=SUBMITTED)
    state_modified = models.DateTimeField(_("State modified"), auto_now_add=True)

    price = models.DecimalField(_("Price"), max_digits=12, decimal_places=2, default=Decimal("0.00"))
    tax = models.DecimalField(_("Tax"), max_digits=12, decimal_places=2, default=Decimal("0.00"))

    customer_firstname = models.CharField(_("firstname"), max_length=50)
    customer_lastname = models.CharField(_("lastname"), max_length=50)
    customer_email = models.CharField(_("email"), max_length=75)

    sa_content_type = models.ForeignKey(ContentType, models.CASCADE, related_name="order_shipping_address")
    sa_object_id = models.PositiveIntegerField()
    shipping_address = GenericForeignKey("sa_content_type", "sa_object_id")

    ia_content_type = models.ForeignKey(ContentType, models.CASCADE, related_name="order_invoice_address")
    ia_object_id = models.PositiveIntegerField()
    invoice_address = GenericForeignKey("ia_content_type", "ia_object_id")

    shipping_method = models.ForeignKey(
        ShippingMethod, models.SET_NULL, verbose_name=_("Shipping Method"), blank=True, null=True
    )
    shipping_price = models.DecimalField(_("Shipping Price"), max_digits=12, decimal_places=2, default=Decimal("0.00"))
    shipping_tax = models.DecimalField(_("Shipping Tax"), max_digits=12, decimal_places=2, default=Decimal("0.00"))

    payment_method = models.ForeignKey(
        PaymentMethod, models.SET_NULL, verbose_name=_("Payment Method"), blank=True, null=True
    )
    payment_price = models.DecimalField(_("Payment Price"), max_digits=12, decimal_places=2, default=Decimal("0.00"))
    payment_tax = models.DecimalField(_("Payment Tax"), max_digits=12, decimal_places=2, default=Decimal("0.00"))

    account_number = models.CharField(_("Account number"), blank=True, max_length=30)
    bank_identification_code = models.CharField(_("Bank identication code"), blank=True, max_length=30)
    bank_name = models.CharField(_("Bank name"), blank=True, max_length=100)
    depositor = models.CharField(_("Depositor"), blank=True, max_length=100)

    voucher_number = models.CharField(_("Voucher number"), blank=True, max_length=100)
    voucher_price = models.DecimalField(_("Voucher value"), max_digits=12, decimal_places=2, default=Decimal("0.00"))
    voucher_tax = models.DecimalField(_("Voucher tax"), max_digits=12, decimal_places=2, default=Decimal("0.00"))

    message = models.TextField(_("Message"), blank=True)
    pay_link = models.TextField(_("pay_link"), blank=True)

    uuid = models.CharField(max_length=50, editable=False, unique=True, default=get_unique_id_str)
    requested_delivery_date = models.DateTimeField(_("Delivery Date"), null=True, blank=True)

    class Meta:
        ordering = ("-created",)
        app_label = "order"

    def __str__(self):
        return "%s (%s %s)" % (self.created.strftime("%x %X"), self.customer_firstname, self.customer_lastname)

    def get_pay_link(self, request=None):
        """
        Returns a pay link for the selected payment method.
        """
        if self.payment_method.module:
            payment_class = lfs.core.utils.import_symbol(self.payment_method.module)
            payment_instance = payment_class(request=request, order=self)
            try:
                return payment_instance.get_pay_link()
            except AttributeError:
                return ""
        else:
            return ""

    def can_be_paid(self):
        return self.state in (SUBMITTED, PAYMENT_FAILED, PAYMENT_FLAGGED)

    def get_name(self):
        order_name = ""
        for order_item in self.items.all():
            if order_item.product is not None:
                order_name = order_name + order_item.product.get_name() + ", "

        return order_name.strip(", ")

    def price_net(self):
        return self.price - self.tax

    def get_delivery_time(self):
        try:
            return self.delivery_time
        except OrderDeliveryTime.DoesNotExist:
            return None


class OrderItem(models.Model):
    """An order items holds the sold product, its amount and some other relevant
    product values like the price at the time the product has been sold.
    """

    order = models.ForeignKey(Order, models.CASCADE, related_name="items")

    price_net = models.DecimalField(_("Price net"), max_digits=12, decimal_places=2, default=Decimal("0.00"))
    price_gross = models.DecimalField(_("Price gross"), max_digits=12, decimal_places=2, default=Decimal("0.00"))
    tax = models.DecimalField(_("Tax"), max_digits=12, decimal_places=2, default=Decimal("0.00"))

    # A optional reference to the origin product. This is optional in case the
    # product has been deleted. TODO: Decide: Are products able to be delete?
    product = models.ForeignKey(Product, models.SET_NULL, blank=True, null=True)

    # Values of the product at the time the orders has been created
    product_amount = models.DecimalField(_("Product quantity"), max_digits=15, decimal_places=6, blank=True, null=True)
    product_sku = models.CharField(_("Product SKU"), blank=True, max_length=100)
    product_name = models.CharField(_("Product name"), blank=True, max_length=100)
    product_price_net = models.DecimalField(
        _("Product price net"), max_digits=12, decimal_places=2, default=Decimal("0.00")
    )
    product_price_gross = models.DecimalField(
        _("Product price gross"), max_digits=12, decimal_places=2, default=Decimal("0.00")
    )
    product_tax = models.DecimalField(_("Product tax"), max_digits=12, decimal_places=2, default=Decimal("0.00"))

    class Meta:
        app_label = "order"
        ordering = ["id"]

    def __str__(self):
        return "%s" % self.product_name

    @property
    def amount(self):
        if self.product:
            return self.product.get_clean_quantity(self.product_amount)
        else:
            try:
                return int(self.product_amount)
            except (ValueError, TypeError):
                return 1

    def get_properties(self):
        """Returns properties of the order item. Resolves option names for
        select fields.
        """
        properties = []
        for property_value in self.properties.all():
            price = ""
            if property_value.property.is_select_field:
                try:
                    option = PropertyOption.objects.get(pk=int(float(property_value.value)))
                except (PropertyOption.DoesNotExist, ValueError):
                    value = property_value.value
                    price = Decimal("0.00")
                else:
                    value = option.name
                    price = option.price
            elif property_value.property.is_number_field:
                format_string = "%%.%sf" % property_value.property.decimal_places
                try:
                    value = format_string % float(property_value.value)
                except ValueError:
                    value = "%.2f" % float(property_value.value)
            else:
                value = property_value.value

            properties.append(
                {
                    "name": property_value.property.name,
                    "title": property_value.property.title,
                    "unit": property_value.property.unit,
                    "display_price": property_value.property.display_price,
                    "value": value,
                    "price": price,
                    "obj": property_value.property,
                }
            )

        return properties


class OrderItemPropertyValue(models.Model):
    """Stores a value for a property and order item.

    **Attributes**

    order_item
        The order item - and in this way the product - for which the value
        should be stored.

    property
        The property for which the value should be stored.

    value
        The value which is stored.
    """

    order_item = models.ForeignKey(OrderItem, models.CASCADE, verbose_name=_("Order item"), related_name="properties")
    property = models.ForeignKey(Property, models.CASCADE, verbose_name=_("Property"))
    value = models.CharField("Value", blank=True, max_length=100)

    class Meta:
        app_label = "order"


class OrderDeliveryTime(DeliveryTimeBase):
    order = models.OneToOneField(Order, models.CASCADE, verbose_name=_("Order"), related_name="delivery_time")

    def _get_instance(self, min_value, max_value, unit):
        return self.__class__(min=min_value, max=max_value, unit=unit, order=self.order)

    def __str__(self):
        return "[{0}] {1}".format(self.order.number, self.round().as_string())

    class Meta:
        verbose_name = _("Order delivery time")
        verbose_name_plural = _("Order delivery times")
        app_label = "order"
