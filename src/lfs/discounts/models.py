# django imports
from django.db import models
from django.http import HttpRequest
from django.utils.translation import gettext_lazy as _

# lfs imports
from lfs.catalog.models import Product
from lfs.core.money import round_money, to_decimal
import lfs.criteria.utils
from lfs.criteria.base import Criteria
from lfs.discounts.settings import DISCOUNT_TYPE_CHOICES
from lfs.discounts.settings import DISCOUNT_TYPE_ABSOLUTE
from lfs.tax.models import Tax


class Discount(models.Model, Criteria):
    """
    A discount which is given to the customer if several criteria
    fullfilled.

    **Attributes:**

    name
        The name of the discount. This can be displayed to the customer.

    active
        Activate/Deactivate discount

    value
        The value of the discount, can be absolute or percentage dependend on
        the type of the discount.

    type
        The type of the discount. Absolute or percentage.

    tax
        The included tax within the discount.

    sku
        The SKU of the discount.

    sums_up
        Whether discount can be summed up with other discounts/vouchers

    products
        Products that discount applies to

    """

    name = models.CharField(_("Name"), max_length=100)
    active = models.BooleanField(_("Active"), default=False)
    value = models.FloatField(_("Value"))
    type = models.PositiveSmallIntegerField(_("Type"), choices=DISCOUNT_TYPE_CHOICES, default=DISCOUNT_TYPE_ABSOLUTE)
    tax = models.ForeignKey(Tax, models.SET_NULL, verbose_name=_("Tax"), blank=True, null=True)
    sku = models.CharField(_("SKU"), blank=True, max_length=50)
    sums_up = models.BooleanField(_("Sums up"), default=True, help_text=_("Sums up with other discounts/vouchers"))
    products = models.ManyToManyField(Product, verbose_name=_("Products"), related_name="discounts")

    def __str__(self):
        return self.name

    def get_tax(self, request: HttpRequest, product: Product | None = None) -> float:
        """Returns the absolute tax of the discount, rounded to cents: the share of its tax rate of the rounded gross
        price, or without a tax, a percentage discount's share of the cart's tax."""
        price_gross = round_money(self.get_price_gross(request, product))
        if self.tax:
            rate = to_decimal(self.tax.rate)
            return float(round_money(price_gross * rate / (100 + rate)))
        else:
            if self.type == DISCOUNT_TYPE_ABSOLUTE:
                return 0.0
            else:
                cart = lfs.cart.utils.get_cart(request)
                return float(round_money(to_decimal(cart.get_tax(request)) * to_decimal(self.value) / 100))

    def get_price_net(self, request: HttpRequest, product: Product | None = None) -> float:
        """Returns the net price of the discount: the rounded gross price minus the rounded tax."""
        return float(round_money(self.get_price_gross(request, product)) - round_money(self.get_tax(request, product)))

    def get_price_gross(self, request: HttpRequest, product: Product | None = None) -> float:
        """Return the gross price of the discount, rounded to cents.

        A discount limited to products applies to the cart lines of those products: an absolute one takes its value
        off each piece, but never more than the line costs; a percentage one takes its share of the line. Without
        products, an absolute discount is its value once, a percentage one a share of the cart (or ``product``).
        """
        return float(round_money(self._get_unrounded_price_gross(request, product)))

    def _get_unrounded_price_gross(self, request: HttpRequest, product: Product | None) -> float:
        # if products exists then discount is applied per product
        if self.products.exists():
            cart = lfs.cart.utils.get_cart(request)

            if cart is not None:
                items = cart.get_items()
                total = 0.0
                if items.exists():
                    for item in items.filter(product__in=self.products.all()):
                        if self.type == DISCOUNT_TYPE_ABSOLUTE:
                            total += min(self.value * item.amount, item.get_price_gross(request))
                        else:
                            total += item.get_price_gross(request) * (self.value / 100)
                return total

            elif product is not None:
                if self.products.filter(pk=product.pk).exists():
                    return product.get_price_gross(request) * (self.value / 100)

        else:
            if self.type == DISCOUNT_TYPE_ABSOLUTE:
                return self.value

            cart = lfs.cart.utils.get_cart(request)

            if cart is not None:
                return cart.get_price_gross(request) * (self.value / 100)
            elif product is not None:
                return product.get_price_gross(request) * (self.value / 100)

        return 0.0

    def is_valid(self, request, product=None):
        if self.products.exists():
            cart = lfs.cart.utils.get_cart(request)
            if cart is None or not cart.get_items().filter(product__in=self.products.all()).exists():
                return False
        return super(Discount, self).is_valid(request, product)
