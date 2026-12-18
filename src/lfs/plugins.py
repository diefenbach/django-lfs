# python imports
from decimal import ROUND_CEILING, Decimal

# django imports
from django import forms
from django.db import models

# lfs imports
import lfs

from lfs.core.money import MoneyAmounts, calculated_money, round_money, to_decimal, to_quantity
from lfs.payment.settings import PM_ORDER_IMMEDIATELY, PM_ORDER_ACCEPTED, PM_MSG_TOP, PM_MSG_FORM
from lfs.order.settings import PAID

# Prevent deleting from vsc:organizeImports=true
_1 = PM_ORDER_IMMEDIATELY
_2 = PM_ORDER_ACCEPTED
_3 = PM_MSG_TOP
_4 = PM_MSG_FORM
_5 = PAID


class OrderNumberGenerator(models.Model):
    """
    Base class from which all order number generators should inherit.

    **Attributes:**

    id
        The unique id of the order number generator.
    """

    id = models.CharField(primary_key=True, max_length=20)

    class Meta:
        abstract = True

    def init(self, request, order):
        """
        Initializes the order number generator. This method is called
        automatically from LFS.
        """
        self.request = request
        self.order = order
        self.user = request.user
        self.customer = lfs.customer.utils.get_customer(request)
        self.cart = lfs.cart.utils.get_cart(request)

    def get_next(self, formatted=True):
        """
        Returns the next order number as string. Derived classes must implement
        this method.

        **Parameters:**

        formatted
            If True the number will be returned within the stored format, which
            is based on Python default string formatting operators, e.g.
            ``%04d``.
        """
        raise NotImplementedError

    def exclude_form_fields(self):
        """
        Returns a list of fields, which are excluded from the model form, see
        also ``get_form``.
        """
        return ("id",)

    def get_form(self, **kwargs):
        """
        Returns the form which is used within the shop preferences management
        interface.

        All parameters are passed to the form.
        """

        class OrderNumberGeneratorForm(forms.ModelForm):
            class Meta:
                model = self
                exclude = self.exclude_form_fields()

        return OrderNumberGeneratorForm(**kwargs)


class PaymentMethodProcessor(object):
    """
    Base class from which all 3rd-party payment method processors should inherit.

    **Attributes:**

    request
        The current request.

    cart
        The current cart. This is only set, when create order time is ACCEPTED.

    order
        The current order. This is only set, when create order time is
        IMMEDIATELY.
    """

    def __init__(self, request, cart=None, order=None):
        self.request = request
        self.cart = cart
        self.order = order

    def process(self):
        """
        Implements the processing of the payment method. Returns a dictionary
        with several status codes, see below.

        **Return Values:**

        This values are returned within a dictionary.

        accepted (mandatory)
            Indicates whether the payment is accepted or not. if this is
            ``False`` the customer keeps on the checkout page and gets
            ``message`` (if given) below. If this is ``True`` the customer will
            be redirected to next_url (if given).

        message (optional)
            This message is displayed on the checkout page, when the order is
            not accepted.

        message_location (optional)
            The location, where the message is displayed.

        next_url (optional)
            The url to which the user is redirect after the payment has been
            processed. if this is not given the customer is redirected to the
            default thank-you page.

        order_state (optional)
            The state in which the order should be set. It's just PAID. If it's
            not given the state keeps in SUBMITTED.
        """
        raise NotImplementedError

    def get_create_order_time(self):
        """
        Returns the time when the order should be created. It is one of:

        PM_ORDER_IMMEDIATELY
            The order is created immediately before the payment is processed.

        PM_ORDER_ACCEPTED
            The order is created when the payment has been processed and
            accepted.
        """
        raise NotImplementedError

    def get_pay_link(self):
        """
        Returns a link to the payment service to pay the current order, which
        is displayed on the thank-you page and the order confirmation mail. In
        this way the customer can pay the order again if something has gone
        wrong.
        """
        return None


class PriceCalculator(object):
    """
    This is the base class that pricing calculators must inherit from.

    Every price a calculator returns is a ``Decimal`` rounded to cents, and gross is net plus tax by the rounding rule
    of ``lfs.core.money``: with a price that includes tax the gross price is rounded and the tax is the rounded share
    of it, with a price that excludes tax the net price is rounded and the tax is the rounded share added to it. So
    the product page shows the unit price the cart charges. Tax rates are Decimals, not rounded.

    A subclass that overrides a getter and returns a float (as calculators written for LFS 1.x do) still works: LFS
    converts the value where it calls the getter and emits a ``DeprecationWarning``.

    **Attributes:**

    product
        The product for which the price is calculated.

    request
        The current request.
    """

    def __init__(self, request, product, **kwargs):
        self.request = request
        self.product = product

    def get_effective_price(self, amount=1):
        """Effective price is used for sorting and filtering.
            Usually it is same as value from get_price but in some cases it might differ (eg. if we add eco tax to
            product price)

        **Parameters:**

        amount
            The amount of products for which the price is calculated.
        """
        return self.get_price(amount)

    def get_price(self, with_properties: bool = True, amount: float | Decimal = 1) -> Decimal:
        """
        Returns the stored price of the product without any tax calculations, rounded to cents.
        It takes variants, properties and sale prices into account, though.

        **Parameters:**

        with_properties
            If the instance is a configurable product and with_properties is
            True the prices of the default properties are added to the price.

        amount
            The amount of products for which the price is calculated.
        """
        product = self.product

        if product.is_product_with_variants() and product.get_default_variant():
            product = product.get_default_variant()

        if product.get_for_sale():
            # A variant without a for-sale price of its own costs its parent's stored one (see get_for_sale_price),
            # never the for-sale price of the parent's default variant: with "Variant with the cheapest price" that
            # variant is found by these prices, which recursed endlessly.
            return product.get_for_sale_price(self.request, with_properties)
        if product.is_variant() and not product.active_price:
            return round_money(product.parent.price)
        return round_money(product.price)

    def get_price_net(self, with_properties: bool = True, amount: float | Decimal = 1) -> Decimal:
        """
        Returns the net price of the product, rounded to cents: the price of ``get_price`` after taxes, see the class.

        **Parameters:**

        with_properties
            If the instance is a configurable product and with_properties is
            True the prices of the default properties are added to the price.

        amount
            The amount of products for which the price is calculated.
        """
        return self._amounts("get_price", with_properties, amount).net

    def get_price_gross(self, with_properties: bool = True, amount: float | Decimal = 1) -> Decimal:
        """
        Returns the real gross price of the product, rounded to cents. This is the base of
        all price and tax calculations.

        **Parameters:**

        with_properties
            If the instance is a configurable product and with_properties is
            True the prices of the default properties are added to the price.

        amount
            The amount of products for which the price is calculated.
        """
        return self._amounts("get_price", with_properties, amount).gross

    def get_standard_price(self, with_properties: bool = True, amount: float | Decimal = 1) -> Decimal:
        """
        Returns always the stored standard price for the product, rounded to cents. Independent
        whether the product is for sale or not. If you want the real price of
        the product use ``get_price`` instead.

        **Parameters:**

        with_properties
            If the instance is a configurable product and with_properties is
            True the prices of the default properties are added to the price.

        amount
            The amount of products for which the price is calculated.
        """
        product = self.product

        if product.is_product_with_variants() and product.get_default_variant():
            product = product.get_default_variant()

        if product.is_variant() and not product.active_price:
            product = product.parent

        price = to_decimal(product.price)
        if with_properties and product.is_configurable_product():
            price += product.get_default_properties_price()

        return round_money(price)

    def get_standard_price_net(self, with_properties: bool = True, amount: float | Decimal = 1) -> Decimal:
        """
        Returns always the standard net price for the product, rounded to cents. Independent
        whether the product is for sale or not. If you want the real net price
        of the product use ``get_price_net`` instead.

        **Parameters:**

        with_properties
            If the instance is a configurable product and with_properties is
            True the prices of the default properties are added to the price.

        amount
            The amount of products for which the price is calculated.
        """
        return self._amounts("get_standard_price", with_properties, amount).net

    def get_standard_price_gross(self, with_properties: bool = True, amount: float | Decimal = 1) -> Decimal:
        """
        Returns always the gross standard price for the product, rounded to cents. Independent
        whether the product is for sale or not. If you want the real gross
        price of the product use ``get_price_gross`` instead.

        **Parameters:**

        with_properties
            If the instance is a configurable product and with_properties is
            True the prices of the default properties are added to the price.

        amount
            The amount of products for which the price is calculated.
        """
        return self._amounts("get_standard_price", with_properties, amount).gross

    def get_for_sale_price(self, with_properties: bool = True, amount: float | Decimal = 1) -> Decimal:
        """
        Returns the stored sale price for the product, rounded to cents.

        **Parameters:**

        with_properties
            If the instance is a configurable product and with_properties is
            True the prices of the default properties are added to the price.

        amount
            The amount of products for which the price is calculated.
        """
        product = self.product

        if product.is_product_with_variants() and product.get_default_variant():
            product = product.get_default_variant()

        if product.is_variant() and not product.active_for_sale_price:
            product = product.parent

        price = to_decimal(product.for_sale_price)
        if with_properties and product.is_configurable_product():
            price += product.get_default_properties_price()

        return round_money(price)

    def get_for_sale_price_net(self, with_properties: bool = True, amount: float | Decimal = 1) -> Decimal:
        """
        Returns the sale net price for the product, rounded to cents.

        **Parameters:**

        with_properties
            If the instance is a configurable product and with_properties is
            True the prices of the default properties are added to the price.

        amount
            The amount of products for which the price is calculated.
        """
        return self._amounts("get_for_sale_price", with_properties, amount).net

    def get_for_sale_price_gross(self, with_properties: bool = True, amount: float | Decimal = 1) -> Decimal:
        """
        Returns the sale gross price for the product, rounded to cents.

        **Parameters:**

        with_properties
            If the instance is a configurable product and with_properties is
            True the prices of the default properties are added to the price.

        amount
            The amount of products for which the price is calculated.
        """
        return self._amounts("get_for_sale_price", with_properties, amount).gross

    def get_base_price(self, with_properties: bool = True, amount: float | Decimal = 1) -> Decimal:
        """
        Returns the base price of the product: the price per base price unit, rounded to cents, or 0 without a
        base price amount.

        **Parameters:**

        with_properties
            If the instance is a configurable product and with_properties is
            True the prices of the default properties are added to the price.

        amount
            The amount of products for which the price is calculated.
        """
        return self._base_price("get_price", with_properties, amount)

    def get_base_price_net(self, with_properties: bool = True, amount: float | Decimal = 1) -> Decimal:
        """
        Returns the net base price of the product, rounded to cents (see ``get_base_price``).

        **Parameters:**

        with_properties
            If the instance is a configurable product and with_properties is
            True the prices of the default properties are added to the price.

        amount
            The amount of products for which the price is calculated.
        """
        return self._base_price("get_price_net", with_properties, amount)

    def get_base_price_gross(self, with_properties: bool = True, amount: float | Decimal = 1) -> Decimal:
        """
        Returns the gross base price of the product, rounded to cents (see ``get_base_price``).

        **Parameters:**

        with_properties
            If the instance is a configurable product and with_properties is
            True the prices of the default properties are added to the price.

        amount
            The amount of products for which the price is calculated.
        """
        return self._base_price("get_price_gross", with_properties, amount)

    def get_base_packing_price(self, with_properties: bool = True, amount: float | Decimal = 1) -> Decimal:
        """
        Returns the price of one packing unit of the product, rounded to cents.

        **Parameters:**

        with_properties
            If the instance is a configurable product and with_properties is
            True the prices of the default properties are added to the price.

        amount
            The amount of products for which the price is calculated.
        """
        return round_money(self._call("get_price", with_properties, amount) * self._calc_packing_amount())

    def get_base_packing_price_net(self, with_properties: bool = True, amount: float | Decimal = 1) -> Decimal:
        """
        Returns the net price of one packing unit of the product, rounded to cents.

        **Parameters:**

        with_properties
            If the instance is a configurable product and with_properties is
            True the prices of the default properties are added to the price.

        amount
            The amount of products for which the price is calculated.
        """
        return round_money(self._call("get_price_net", with_properties, amount) * self._calc_packing_amount())

    def get_base_packing_price_gross(self, with_properties: bool = True, amount: float | Decimal = 1) -> Decimal:
        """
        Returns the gross price of one packing unit of the product, rounded to cents.

        **Parameters:**

        with_properties
            If the instance is a configurable product and with_properties is
            True the prices of the default properties are added to the price.

        amount
            The amount of products for which the price is calculated.
        """
        return round_money(self._call("get_price_gross", with_properties, amount) * self._calc_packing_amount())

    def get_customer_tax_rate(self) -> Decimal:
        """
        Returns the tax rate in percent for the current customer and product.
        """
        from lfs.customer_tax.utils import get_customer_tax_rate

        return to_decimal(get_customer_tax_rate(self.request, self.product))

    def get_customer_tax(self, with_properties: bool = True, amount: float | Decimal = 1) -> Decimal:
        """
        Returns the calculated tax for the current customer and product, rounded to cents: gross minus net.

        **Parameters:**

        with_properties
            If the instance is a configurable product and with_properties is
            True the taxes of the default properties are added to the price.

        amount
            The amount of products for which the tax is calculated.
        """
        return self._call("get_price_gross", with_properties, amount) - self._call(
            "get_price_net", with_properties, amount
        )

    def get_product_tax_rate(self) -> Decimal:
        """
        Returns the stored tax rate of the product in percent. If the product is a variant
        it returns the parent's tax rate.
        """
        from django.core.cache import cache

        if self.product.is_variant():
            obj = self.product.parent
        else:
            obj = self.product

        if obj.tax_id:
            cache_key = "tax_rate_{}".format(obj.tax_id)
            tax_rate = cache.get(cache_key)
            if tax_rate is None:
                tax_rate = obj.tax.rate
                cache.set(cache_key, tax_rate)
            return to_decimal(tax_rate)
        return Decimal(0)

    def get_product_tax(self, with_properties=True):
        """
        Returns the calculated tax for the current product independent of the
        customer.
        """
        raise NotImplementedError

    def price_includes_tax(self):
        """
        Returns True if stored price includes tax. False if not.
        """
        raise NotImplementedError

    def _calc_product_tax_rate(self) -> Decimal:
        """
        Returns the factor of the default tax rate for the product (1.19 for 19 %).
        """
        return (to_decimal(self.get_product_tax_rate()) + 100) / 100

    def _calc_customer_tax_rate(self) -> Decimal:
        """
        Returns the factor of the tax rate for the current customer (1.19 for 19 %).
        """
        return (to_decimal(self.get_customer_tax_rate()) + 100) / 100

    def _calc_packing_amount(self) -> Decimal:
        """Returns the quantity of the smallest number of whole packing units that holds one unit."""
        packing_amount, packing_unit = self.product.get_packing_info()
        if not packing_amount:
            return Decimal(1)
        packing_amount = to_quantity(packing_amount)
        return (1 / packing_amount).to_integral_value(rounding=ROUND_CEILING) * packing_amount

    def _call(self, method: str, *args: object) -> Decimal:
        """Returns the amount of the getter ``method`` as a Decimal; a float from a subclass written for LFS 1.x is
        converted with a warning, see ``lfs.core.money.calculated_money``."""
        return calculated_money(getattr(self, method)(*args), self, method)

    def _amounts(self, method: str, with_properties: bool, amount: float | Decimal) -> MoneyAmounts:
        """Returns the rounded gross, net and tax of the stored price that the getter ``method`` returns, for the
        current customer's tax rate.

        A price that includes tax is the gross price for the product's tax rate: it is converted to the customer's
        rate, rounded, and the tax is its share. A price that excludes tax is the net price; the tax is added.
        """
        price = self._call(method, with_properties, amount)
        rate = to_decimal(self.get_customer_tax_rate())
        if self.price_includes_tax():
            return MoneyAmounts.from_gross(price * self._calc_customer_tax_rate() / self._calc_product_tax_rate(), rate)
        return MoneyAmounts.from_net(price, rate)

    def _base_price(self, method: str, with_properties: bool, amount: float | Decimal) -> Decimal:
        """Returns the price of the getter ``method`` per base price unit, rounded to cents; 0 without a base price
        amount."""
        base_price_amount = self.product.get_base_price_amount()
        if not base_price_amount:
            return Decimal("0.00")
        return round_money(self._call(method, with_properties, amount) / to_quantity(base_price_amount))


class ShippingMethodPriceCalculator(object):
    """
    Base class from which all 3rd-party shipping method prices should inherit.

    Like a ``PriceCalculator`` it returns Decimals rounded to cents, and gross is net plus tax; a subclass written
    for LFS 1.x that returns floats works with a ``DeprecationWarning``.

    **Attributes:**

    request
        The current request.

    shipping_method
        The shipping method for which the price is calculated.
    """

    def __init__(self, request, shipping_method):
        self.shipping_method = shipping_method
        self.request = request

    def get_tax_rate(self) -> Decimal:
        """
        Returns the tax rate in percent of the shipping method: the first valid customer tax or the method's tax.
        """
        from lfs.criteria.utils import get_first_valid
        from lfs.customer_tax.models import CustomerTax
        from django.core.cache import cache

        customer_tax = get_first_valid(self.request, CustomerTax.objects.all(), self.shipping_method)
        if customer_tax:
            return to_decimal(customer_tax.rate)

        cache_key = "shipping_method_tax_{}".format(self.shipping_method.pk)
        tax_rate = cache.get(cache_key)
        if tax_rate is None:
            if self.shipping_method.tax_id is None:
                tax_rate = 0
            else:
                tax_rate = self.shipping_method.tax.rate
            cache.set(cache_key, tax_rate, 60)
        return to_decimal(tax_rate)

    def get_price(self) -> Decimal:
        """
        Returns the stored price without any calculations, rounded to cents: the first valid additional price of the
        shipping method, or its own price.
        """
        from lfs.criteria import utils as criteria_utils

        price = criteria_utils.get_first_valid(self.request, self.shipping_method.prices.all())
        if price:
            return round_money(price.price)
        return round_money(self.shipping_method.price)

    def _stored_price(self) -> Decimal:
        """Returns ``get_price`` as a Decimal, also from a subclass written for LFS 1.x (with a warning)."""
        return calculated_money(self.get_price(), self, "get_price")

    def get_price_net(self) -> Decimal:
        """
        Returns the net price of the shipping method, rounded to cents.
        """
        raise NotImplementedError

    def get_price_gross(self) -> Decimal:
        """
        Returns the gross price of the shipping method, rounded to cents.
        """
        raise NotImplementedError

    def get_tax(self) -> Decimal:
        """
        Returns the total tax of the shipping method: gross minus net.
        """
        return calculated_money(self.get_price_gross(), self, "get_price_gross") - calculated_money(
            self.get_price_net(), self, "get_price_net"
        )
