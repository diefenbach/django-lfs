from decimal import Decimal
from typing import TYPE_CHECKING

from django.contrib import messages
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect
from django.urls import reverse
from django.utils.translation import gettext as _

from lfs.core.money import MoneyAmounts, to_decimal
from lfs.core.signals import order_submitted
from lfs.criteria import utils as criteria_utils
from lfs.customer import utils as customer_utils
from lfs.payment.models import PaymentMethod
from lfs.payment.settings import PM_ORDER_IMMEDIATELY

if TYPE_CHECKING:
    from lfs.shipping.utils import Costs


def update_to_valid_payment_method(request, customer, save=False):
    """
    After this method has been called the given customer has a valid payment
    method.
    """
    valid_sms = get_valid_payment_methods(request)

    if customer.selected_payment_method not in valid_sms:
        customer.selected_payment_method = get_default_payment_method(request)
        if save:
            customer.save()


def get_valid_payment_methods(request):
    """
    Returns all valid payment methods (aka. selectable) for given request as
    list.
    """
    result = []
    for pm in PaymentMethod.objects.filter(active=True):
        if pm.is_valid(request):
            result.append(pm)
    return result


def get_valid_payment_method_by_id(request: HttpRequest, payment_method_id: str | None) -> PaymentMethod | None:
    """Returns the payment method with the given id (e.g. sent by a form) if it is valid for the request now, or None
    for an inactive, invalid, unknown or malformed id."""
    for payment_method in get_valid_payment_methods(request):
        if str(payment_method.id) == payment_method_id:
            return payment_method
    return None


def get_default_payment_method(request):
    """
    Returns the default payment method for given request.
    """
    active_payment_methods = PaymentMethod.objects.filter(active=True)
    return criteria_utils.get_first_valid(request, active_payment_methods)


def get_selected_payment_method(request):
    """
    Returns the selected payment method for given request. This could either
    be an explicitly selected payment method of the current user or the default
    payment method.
    """
    customer = customer_utils.get_customer(request)
    if customer and customer.selected_payment_method:
        return customer.selected_payment_method
    else:
        return get_default_payment_method(request)


def get_payment_costs(request: HttpRequest, payment_method: PaymentMethod | None) -> "Costs":
    """
    Returns the payment price and tax for the given request as Decimals rounded to cents: the price is gross, the tax
    its rounded share, and the net price gross minus tax.
    """
    if payment_method is None:
        return {"price_net": Decimal("0.00"), "tax": Decimal("0.00"), "price_gross": Decimal("0.00")}

    try:
        tax_rate = payment_method.tax.rate
    except AttributeError:
        tax_rate = 0

    price = criteria_utils.get_first_valid(request, payment_method.prices.all())
    # TODO: this assumes that payment price is given as gross price, we have to add payment processor here
    gross = payment_method.price if price is None else price.price
    amounts = MoneyAmounts.from_gross(gross, to_decimal(tax_rate))

    return {"price_net": amounts.net, "tax": amounts.tax, "price_gross": amounts.gross}


def process_payment(request: HttpRequest) -> HttpResponse:
    """
    Processes the payment of the cart with the selected payment method and returns the response for the
    customer: the payment module's (e.g. a redirect to the provider) or a redirect to the thank-you page.

    A payment module that creates the order immediately gets the order, otherwise the cart. Without a cart
    (the form sent again after the order) nothing is ordered or paid. First the customer's voucher is reserved
    (``lfs.voucher.utils.reserve_voucher``) on every path, so neither an order nor a payment can take a use that
    another customer paying at a provider holds; the order then consumes the reservation. When other orders or
    active reservations used up the customer's voucher meanwhile, nothing is ordered or paid: the customer gets a
    message and the check-and-pay page again, which shows the order without the voucher.
    """
    from lfs.core.utils import import_symbol
    from lfs.order.utils import VoucherUsedUp, add_order
    from lfs.cart.utils import get_cart
    from lfs.voucher.utils import reserve_voucher

    # Without a cart the order has been placed already, e.g. the form was sent twice: no second order, no
    # payment for nothing; the customer gets the thank-you page of the first one.
    cart = get_cart(request)
    if cart is None:
        return redirect(reverse("lfs_thank_you"))

    try:
        if not reserve_voucher(request):
            raise VoucherUsedUp()
        payment_method = get_selected_payment_method(request)

        if payment_method.module:
            payment_class = import_symbol(payment_method.module)
            payment_instance = payment_class(request)

            create_order_time = payment_instance.get_create_order_time()
            if create_order_time == PM_ORDER_IMMEDIATELY:
                order = add_order(request)
                payment_instance.order = order
                result = payment_instance.process()
                if result.get("order_state"):
                    order.state = result.get("order_state")
                    order.save()
                order_submitted.send(sender=order, request=request)
                return result
            else:
                payment_instance.cart = cart
                return payment_instance.process()
        else:
            order = add_order(request)
            order_submitted.send(sender=order, request=request)
            return redirect(reverse("lfs_thank_you"))
    except VoucherUsedUp:
        messages.warning(request, _("The voucher has been used up meanwhile, please check your order."))
        return redirect(reverse("lfs_checkout_check_and_pay"))
