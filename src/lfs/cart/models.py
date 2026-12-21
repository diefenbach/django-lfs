import ast
import operator
import re
import logging
from decimal import Decimal

from django.conf import settings
from django.contrib.auth.models import User
from django.core.cache import cache
from django.db import models
from django.http import HttpRequest
from django.utils import formats
from django.utils.translation import gettext_lazy as _

from lfs.catalog.models import Product, PropertyGroup
from lfs.catalog.settings import PRODUCT_WITH_VARIANTS, VARIANT
from lfs.catalog.models import Property
from lfs.catalog.models import PropertyOption
from lfs.core.money import MoneyAmounts, sum_money, to_decimal, to_quantity


logger = logging.getLogger(__name__)

_BINARY_OPERATORS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}
_UNARY_OPERATORS = {ast.UAdd: operator.pos, ast.USub: operator.neg}


def _evaluate_arithmetic(expression: str) -> Decimal:
    """Return the exact value of ``expression``, which may only hold numbers, ``+ - * /``, signs and parentheses.

    Used instead of ``eval`` for the price formula a manager enters. The numbers are read as Decimals as they are
    written (``1.1`` is exactly 1.1, not the float next to it). Raises ``ValueError`` for anything else (names,
    calls, ``**``, ...) and ``SyntaxError`` for a malformed expression.
    """

    def evaluate(node: ast.expr) -> Decimal:
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            return Decimal(str(node.value))
        if isinstance(node, ast.BinOp) and type(node.op) in _BINARY_OPERATORS:
            return _BINARY_OPERATORS[type(node.op)](evaluate(node.left), evaluate(node.right))
        if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY_OPERATORS:
            return _UNARY_OPERATORS[type(node.op)](evaluate(node.operand))
        raise ValueError(f"Not allowed in a price formula: {ast.unparse(node)}")

    return evaluate(ast.parse(expression, mode="eval").body)


class Cart(models.Model):
    """
    A cart is a container for products which are supposed to be bought by a
    shop customer.

    **Attributes**

    user
       The user to which the cart belongs to

    session
       The session to which the cart belongs to

    creation_date
        The creation date of the cart

    modification_date
        The modification date of the cart

    A cart can be assigned either to the current logged in User (in case
    the shop user is logged in) or to the current session (in case the shop
    user is not logged in).

    A cart is only created if it needs to, i.e. when the shop user adds
    something to the cart.
    """

    # TODO: Keep cart for now, when the user is deleted for reporting or similar,
    # can be deleted later by a maintenance script or something else.
    user = models.ForeignKey(User, models.SET_NULL, verbose_name=_("User"), blank=True, null=True, related_name="cart")
    session = models.CharField(_("Session"), blank=True, max_length=100)
    creation_date = models.DateTimeField(_("Creation date"), auto_now_add=True)
    modification_date = models.DateTimeField(_("Modification date"), auto_now=True)

    def __str__(self):
        return "%s, %s" % (self.user, self.session)

    def add(self, product, properties_dict=None, amount=1):
        """
        Adds passed product to the cart.

        **Parameters**

        product
            The product which is added.

        properties
            The properties which have been selected by the shop customer
            for the product.

        Returns the newly created cart item.
        """
        amount = to_quantity(amount)
        if product.is_configurable_product():
            cart_item = self.get_item(product, properties_dict)
            if cart_item:
                cart_item.amount += amount
                cart_item.save()
            else:
                cart_item = CartItem.objects.create(cart=self, product=product, amount=amount)
                if properties_dict:
                    for key, item in properties_dict.items():
                        property_id = item["property_id"]
                        property_group_id = item["property_group_id"] if item["property_group_id"] != "0" else None
                        value = item["value"]
                        try:
                            Property.objects.get(pk=property_id)
                        except Property.DoesNotExist:
                            pass
                        else:
                            CartItemPropertyValue.objects.create(
                                cart_item=cart_item,
                                property_group_id=property_group_id,
                                property_id=property_id,
                                value=value,
                            )
        else:
            try:
                cart_item = CartItem.objects.get(cart=self, product=product)
            except CartItem.DoesNotExist:
                cart_item = CartItem.objects.create(cart=self, product=product, amount=amount)
            else:
                cart_item.amount += amount
                cart_item.save()

        cache_key = "%s-cart-items-%s" % (settings.CACHE_MIDDLEWARE_KEY_PREFIX, self.id)
        cache.delete(cache_key)

        return cart_item

    def get_amount_of_items(self):
        """
        Returns the amount of items of the cart.
        """
        amount = 0
        for item in self.get_items():
            amount += item.amount
        return amount

    def get_item(self, product, properties_dict):
        """
        Returns the item for passed product and properties or None if there
        is none.
        """
        properties_dict_keys = [
            "{0}_{1}_{2}".format(item["property_group_id"], item["property_id"], item["value"])
            for item in properties_dict.values()
        ]
        properties_dict_keys = sorted(properties_dict_keys)
        properties_dict_key = "-".join(properties_dict_keys)
        for item in CartItem.objects.filter(cart=self, product=product):
            item_props = []
            for pv in item.properties.all():
                property_group_id = pv.property_group_id if pv.property_group_id else "0"
                key = "{0}_{1}_{2}".format(property_group_id, pv.property_id, pv.value)
                item_props.append(key)
            item_props = sorted(item_props)
            item_props_key = "-".join(item_props)
            if item_props_key == properties_dict_key:
                return item

        return None

    def get_items(self):
        """
        Returns the items of the cart whose products are active (see ``Product.is_active``); the others stay stored
        but are neither shown nor ordered: a variant counts only while its product is active and still a product
        with variants.
        """
        self._update_product_amounts()
        cache_key = "%s-cart-items-%s" % (settings.CACHE_MIDDLEWARE_KEY_PREFIX, self.id)
        items = cache.get(cache_key)
        if items is None:
            items = CartItem.objects.select_related().filter(
                models.Q(cart=self, product__active=True)
                & (
                    ~models.Q(product__sub_type=VARIANT)
                    | models.Q(product__parent__active=True, product__parent__sub_type=PRODUCT_WITH_VARIANTS)
                )
            )
            cache.set(cache_key, items)
        return items

    def get_delivery_time(self, request):
        """
        Returns the delivery time object with the maximal delivery time of all
        products within the cart. Takes the selected shipping method into account.
        """
        import lfs.shipping.utils

        max_delivery_time = None
        for item in self.get_items():
            delivery_time = lfs.shipping.utils.get_product_delivery_time(request, item.product, for_cart=True)
            if (max_delivery_time is None) or (delivery_time.as_hours() > max_delivery_time.as_hours()):
                max_delivery_time = delivery_time
        return max_delivery_time

    def get_price_gross(self, request: HttpRequest, total: bool = False) -> Decimal:
        """
        Returns the total gross price of all items: the sum of the rounded lines.
        """
        return sum_money(item.get_line_amounts(request).gross for item in self.get_items())

    def get_price_net(self, request: HttpRequest) -> Decimal:
        """
        Returns the total net price of all items: the sum of the rounded lines.
        """
        return sum_money(item.get_line_amounts(request).net for item in self.get_items())

    def get_tax(self, request: HttpRequest) -> Decimal:
        """
        Returns the total tax of all items: the sum of the rounded lines.
        """
        return sum_money(item.get_line_amounts(request).tax for item in self.get_items())

    def get_total_price_gross(self, request):
        """
        Returns the total gross price of the cart including shipping, payment costs, discounts and voucher.
        """
        return self.get_order_data(request)[0]

    def get_order_data(self, request):
        """
        Returns all data needed to create an order.

        The price and tax are the sums of the rounded parts (items, shipping, payment, discounts, voucher), never
        below zero; see ``lfs.core.money``. All amounts, also in the dicts of shipping and payment costs, voucher
        and discounts, are Decimals rounded to cents.
        """
        # circular imports
        from lfs.discounts.utils import choose_discounts, get_discounts_data
        from lfs.payment import utils as payment_utils
        from lfs.shipping import utils as shipping_utils
        from lfs.voucher.utils import get_voucher_data

        shipping_method = shipping_utils.get_selected_shipping_method(request)
        shipping_costs = shipping_utils.get_shipping_costs(request, shipping_method)

        payment_method = payment_utils.get_selected_payment_method(request)
        payment_costs = payment_utils.get_payment_costs(request, payment_method)

        prices = [self.get_price_gross(request), shipping_costs["price_gross"], payment_costs["price_gross"]]
        taxes = [self.get_tax(request), shipping_costs["tax"], payment_costs["tax"]]

        # get voucher data (if voucher exists)
        voucher_data = get_voucher_data(request, self)

        # get discounts data
        discounts_data = get_discounts_data(request)

        discounts, use_voucher = choose_discounts(voucher_data, discounts_data)

        for discount in discounts:
            prices.append(-discount["price_gross"])
            taxes.append(-discount["tax"])

        if use_voucher:
            prices.append(-voucher_data["voucher_value"])
            taxes.append(-voucher_data["voucher_tax"])

        return (
            max(sum_money(prices), Decimal("0.00")),
            max(sum_money(taxes), Decimal("0.00")),
            shipping_method,
            shipping_costs,
            payment_method,
            payment_costs,
            voucher_data,
            discounts_data,
            use_voucher,
            discounts,
        )

    def _update_product_amounts(self):
        items = CartItem.objects.select_related("product").filter(
            cart=self, product__active=True, product__manage_stock_amount=True
        )
        updated = False
        for item in items:
            if item.amount > item.product.stock_amount and not item.product.order_time:
                if item.product.stock_amount == 0:
                    item.delete()
                else:
                    item.amount = item.product.stock_amount
                    item.save()
                updated = True
        if updated:
            cache_key = "%s-cart-items-%s" % (settings.CACHE_MIDDLEWARE_KEY_PREFIX, self.id)
            cache.delete(cache_key)

    class Meta:
        app_label = "cart"


class CartItem(models.Model):
    """
    A cart item belongs to a cart. It stores the product and the amount of the
    product which has been taken into the cart.

    **Attributes**

    cart
        The cart the cart item belongs to.

    product
        A reference to a product which is supposed to be bought.

    amount
       Amount of the product which is supposed to be bought.

    creation_date
        The creation date of the cart item.

    modification_date
        The modification date of the cart item.
    """

    cart = models.ForeignKey(Cart, models.CASCADE, verbose_name=_("Cart"))
    product = models.ForeignKey(Product, models.CASCADE, verbose_name=_("Product"))
    amount = models.DecimalField(_("Quantity"), max_digits=15, decimal_places=6, blank=True, null=True)
    creation_date = models.DateTimeField(_("Creation date"), auto_now_add=True)
    modification_date = models.DateTimeField(_("Modification date"), auto_now=True)

    class Meta:
        ordering = ["id"]
        app_label = "cart"

    def __str__(self):
        return "Product: %(product)s, Quantity: %(amount)f, Cart: %(cart)s" % {
            "product": self.product,
            "amount": self.amount,
            "cart": self.cart,
        }

    def get_price_net(self, request: HttpRequest) -> Decimal:
        """
        Returns the net price of the line (the item's product times its amount), rounded to cents.
        """
        return self.get_line_amounts(request).net

    def get_price_gross(self, request: HttpRequest) -> Decimal:
        """
        Returns the gross price of the line (the item's product times its amount), rounded to cents.
        """
        return self.get_line_amounts(request).gross

    def get_tax(self, request: HttpRequest) -> Decimal:
        """
        Returns the tax of the line, rounded to cents.
        """
        return self.get_line_amounts(request).tax

    def get_product_price_gross(self, request: HttpRequest) -> Decimal:
        """
        Returns the gross price of one unit of the item's product (based on selected properties, etc.), rounded to
        cents.
        """
        return self.get_unit_amounts(request).gross

    def get_product_price_net(self, request: HttpRequest) -> Decimal:
        """
        Returns the net price of one unit of the item's product, rounded to cents.
        """
        return self.get_unit_amounts(request).net

    def get_product_tax(self, request: HttpRequest) -> Decimal:
        """
        Returns the tax of one unit of the item's product, rounded to cents.
        """
        return self.get_unit_amounts(request).tax

    def get_unit_amounts(self, request: HttpRequest) -> MoneyAmounts:
        """
        Returns the rounded gross, net and tax of one unit of the item's product.

        With a price that includes tax the gross price is rounded and the tax is its share of it; with a price that
        excludes tax the net price is rounded and the gross price is the rounded net price plus tax. Either way
        gross is net plus tax.
        """
        return self._get_amounts(request)[0]

    def get_line_amounts(self, request: HttpRequest) -> MoneyAmounts:
        """
        Returns the rounded gross, net and tax of the line: the rounded unit price times the amount, rounded again.

        With a price that includes tax that is the gross price, and the tax is its share of it; with a price that
        excludes tax it is the net price, and the gross price is it plus the rounded tax. Either way gross is net
        plus tax.
        """
        return self._get_amounts(request)[1]

    def _get_amounts(self, request: HttpRequest) -> tuple[MoneyAmounts, MoneyAmounts]:
        """Returns the amounts of one unit and of the line, see ``get_unit_amounts`` and ``get_line_amounts``.

        They are calculated once per request for each stored state of the item (its amount and modification date):
        the cart, its totals and the order all ask for them, and each calculation asks the price calculator, the tax
        rate and every selected property option.

        Limitation: the cache only notices a change of the item. Code that changes anything else the amounts depend on
        in the same request (the customer's country or tax, the product's price or tax, a property option's price) and
        then asks again gets the old amounts; the customer's tax rate is cached per request the same way. Such code
        has to delete ``request._lfs_cart_item_amounts`` first, or ask in the next request.
        """
        cache = getattr(request, "_lfs_cart_item_amounts", None) if request is not None else None
        key = (self.pk, self.amount, self.modification_date)
        if cache is not None and self.pk is not None and key in cache:
            return cache[key]

        rate = to_decimal(self.product.get_tax_rate(request))
        price_includes_tax = self.product.price_includes_tax(request)
        price_gross = self._get_unrounded_product_price_gross(request, price_includes_tax, rate)
        amount = to_quantity(self.amount)
        if price_includes_tax:
            unit = MoneyAmounts.from_gross(price_gross, rate)
            amounts = (unit, MoneyAmounts.from_gross(unit.gross * amount, rate))
        else:
            unit = MoneyAmounts.from_net(price_gross * 100 / (100 + rate), rate)
            amounts = (unit, MoneyAmounts.from_net(unit.net * amount, rate))

        if request is not None and self.pk is not None:
            if cache is None:
                cache = request._lfs_cart_item_amounts = {}
            cache[key] = amounts
        return amounts

    def _get_unrounded_product_price_gross(
        self, request: HttpRequest, price_includes_tax: bool, rate: Decimal
    ) -> Decimal:
        """
        Returns the gross price of one unit as the price calculator gives it, based on selected properties, etc.
        """
        if not self.product.is_configurable_product():
            price = self.product.get_price_gross(request, amount=self.amount)
        else:
            if self.product.active_price_calculation:
                try:
                    price = self.get_calculated_price(request)
                except Exception:
                    # The formula is entered by the manager and evaluated; whatever is wrong with it, the customer
                    # still sees the product's price, and the error goes to the log.
                    logger.exception("Price calculation of product %s failed", self.product.slug)
                    price = self.product.get_price_gross(request, amount=self.amount)
            else:
                price = self.product.get_price_gross(request, with_properties=False, amount=self.amount)
                # Only properties of the product count: a cart item stored before add_to_cart checked them may hold
                # a property of another product.
                configurable_property_keys = self.product.get_configurable_property_keys()
                for cart_property in self.properties.all():
                    property_key = (str(cart_property.property_group_id or 0), str(cart_property.property_id))
                    if property_key not in configurable_property_keys:
                        continue
                    if cart_property.property.is_select_field:
                        try:
                            option = PropertyOption.objects.get(
                                pk=int(float(cart_property.value)), property=cart_property.property
                            )
                        except (PropertyOption.DoesNotExist, AttributeError, ValueError):
                            pass
                        else:
                            try:
                                option_price = to_decimal(option.price)
                            except (TypeError, ValueError):
                                pass
                            else:
                                if not price_includes_tax:
                                    option_price = option_price * (100 + rate) / 100
                                price += option_price
        return price

    def get_calculated_price(self, request: HttpRequest) -> Decimal:
        """
        Returns the calculated gross price of the product based on property
        values and the price calculation field of the product, unrounded; the numbers of the formula count as
        written (see ``_evaluate_arithmetic``).
        """
        pc = self.product.price_calculation
        tokens = self.product.price_calculation.split(" ")

        for token in tokens:
            if token.startswith("property"):
                mo = re.match(r"property\((\d+)\)", token)
                ppv = self.properties.filter(property__id=mo.groups()[0])[0]
                if ppv.property.is_select_field:
                    po = PropertyOption.objects.get(pk=ppv.value)
                    value = po.price
                else:
                    value = float(ppv.value)
                pc = pc.replace(token, str(value))
            elif token.startswith("number"):
                mo = re.match(r"number\((\d+)\)", token)
                pc = pc.replace(token, mo.groups()[0])
            elif token.startswith("product"):
                mo = re.match(r"product\((.+)\)", token)
                value = getattr(self.product, mo.groups()[0])
                pc = pc.replace(token, str(value))

        return _evaluate_arithmetic(pc)

    def get_properties(self):
        """
        Returns properties of the cart item. Resolves option names for select
        fields.
        """
        properties = []
        for prop_dict in self.product.get_properties():
            prop = prop_dict["property"]
            property_group = prop_dict["property_group"]
            price = ""

            try:
                cipv = CartItemPropertyValue.objects.get(cart_item=self, property=prop, property_group=property_group)
            except CartItemPropertyValue.DoesNotExist:
                continue

            if prop.is_select_field:
                try:
                    option = PropertyOption.objects.get(pk=int(float(cipv.value)))
                except (PropertyOption.DoesNotExist, ValueError):
                    value = cipv.value
                    price = Decimal("0.00")
                else:
                    value = option.name
                    price = option.price

            elif prop.is_number_field:
                format_string = "%%.%sf" % prop.decimal_places
                try:
                    value = format_string % float(cipv.value)
                except ValueError:
                    value = formats.localize("%.2f" % float(cipv.value))
            else:
                value = cipv.value

            properties.append(
                {
                    "name": prop.name,
                    "title": prop.title,
                    "unit": prop.unit,
                    "display_price": prop.display_price,
                    "value": value,
                    "price": price,
                    "obj": prop,
                    "property_group": property_group,
                    "property_group_name": property_group.name,
                }
            )

        properties = sorted(properties, key=lambda x: "{0}-{1}".format(x["property_group_name"], x["obj"].position))
        return properties


class CartItemPropertyValue(models.Model):
    """
    Stores a value for a property and item.

    **Attributes**

    cart_item
        The cart item - and in this way the product - for which the value
        should be stored.

    property
        The property for which the value should be stored.

    value
        The value which is stored.
    """

    cart_item = models.ForeignKey(CartItem, models.CASCADE, verbose_name=_("Cart item"), related_name="properties")
    property = models.ForeignKey(Property, models.CASCADE, verbose_name=_("Property"))
    property_group = models.ForeignKey(
        PropertyGroup, models.SET_NULL, verbose_name=_("Property group"), null=True, blank=True
    )
    value = models.CharField("Value", blank=True, max_length=100)

    class Meta:
        app_label = "cart"
