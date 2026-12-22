# python imports
import secrets
from decimal import Decimal
from typing import TYPE_CHECKING

# django imports
from django.db import transaction
from django.db.models import F
from django.http import HttpRequest
from django.utils import timezone

# lfs imports
from .models import Voucher, VoucherOptions, VoucherReservation
from .settings import MESSAGES

if TYPE_CHECKING:
    from lfs.cart.models import Cart


def create_voucher_number() -> str:
    """Return a new random voucher number made from the shop's voucher options (prefix, length, letters, suffix),
    or from the options' defaults when the shop has none. Does not check that the number is unused."""
    options = VoucherOptions.objects.first() or VoucherOptions()
    letters = options.number_letters
    length = options.number_length
    prefix = options.number_prefix
    suffix = options.number_suffix

    number = ""
    for i in range(0, length):
        number += secrets.choice(letters)

    return prefix + number + suffix


def get_current_voucher_number(request):
    """ """
    return request.session.get("voucher", "")


def set_current_voucher_number(request, number):
    """ """
    request.session["voucher"] = number


def delete_current_voucher_number(request):
    """ """
    request.session.pop("voucher", None)


def get_voucher_data(request, cart):
    """Return the customer's voucher (from the session) for ``cart``: the voucher if it is effective, its gross value
    and tax as Decimals rounded to cents (0 if not effective), whether it sums up, its number and the message for the
    customer."""
    from .models import Voucher

    voucher_value = Decimal("0.00")
    voucher_tax = Decimal("0.00")
    sums_up = False
    voucher_number = get_current_voucher_number(request)
    try:
        voucher = Voucher.objects.get(number=voucher_number)
    except Voucher.DoesNotExist:
        voucher = None
        voucher_message = MESSAGES[6]
    else:
        set_current_voucher_number(request, voucher_number)
        is_voucher_effective, voucher_message = voucher.is_effective(request, cart)
        if is_voucher_effective:
            voucher_number = voucher.number
            voucher_value = voucher.get_price_gross(request, cart)
            voucher_tax = voucher.get_tax(request, cart)
            sums_up = voucher.sums_up
        else:
            voucher = None

    return {
        "voucher": voucher,
        "voucher_value": voucher_value,
        "voucher_tax": voucher_tax,
        "sums_up": sums_up,
        "voucher_number": voucher_number,
        "voucher_message": voucher_message,
    }


def reserve_voucher(request: HttpRequest) -> bool:
    """Reserve the voucher of the customer's cart again before the order is created or paid, and return whether
    checkout may go on.

    The cart reserved the voucher when the customer entered it (``reserve_voucher_for_cart``); this refreshes the
    reservation for another ``RESERVATION_MINUTES``. ``process_payment`` calls it first on every path (order before
    payment, payment before order, no payment module), so no order can take a use that another customer holds. A
    payment module that starts the payment in a view of its own instead of in ``process_payment`` may call it there
    before asking the provider, to refresh the reservation, and must not start the payment when it returns False.
    ``add_order`` then consumes the reservation and counts the use without checking the limit, even when the
    reservation expired (the customer may have paid already).

    Returns True when the cart uses no voucher (and releases a reservation it may hold) or when its voucher is
    reserved. Returns False when the voucher's uses and the active reservations of other carts reach its limit, also
    when that made the voucher in the session not effective after the customer saw its discount: then the cart's
    reservation is deleted and the voucher removed from the session, so check and pay shows the order without it. The
    caller must not create an order or start the payment then.
    """
    from lfs.cart.utils import get_cart

    cart = get_cart(request)
    if cart is None:
        return True

    *_, voucher_data, _discounts_data, use_voucher, _discounts = cart.get_order_data(request)
    if not use_voucher:
        VoucherReservation.objects.filter(cart=cart).delete()
        if voucher_data["voucher_message"] in (MESSAGES[2], MESSAGES[7]):
            # The voucher in the session was used up after the customer saw its discount: refuse rather than order
            # at the full price behind the customer's back.
            delete_current_voucher_number(request)
            return False
        return True

    if not reserve_voucher_for_cart(voucher_data["voucher"], cart):
        delete_current_voucher_number(request)
        return False
    return True


def reserve_voucher_for_cart(voucher: Voucher, cart: "Cart") -> bool:
    """Reserve a use of ``voucher`` for ``cart`` for ``RESERVATION_MINUTES`` and return whether a use was left.

    Called when the customer enters the voucher (``lfs.checkout.views_new.set_voucher``) and again by
    ``reserve_voucher`` before the order is created or paid, which refreshes the reservation. A voucher without limit
    is never reserved nor refused; the cart's reservation of another voucher is deleted then. A use is left when the
    voucher's counted uses and the active reservations of other carts stay below its limit; then the cart's
    reservation (of any voucher, a cart holds one) is replaced by this one. Otherwise the cart's reservation of this
    voucher is deleted and a reservation of another voucher kept. Locks the voucher's row while counting, so two
    customers cannot reserve the last use at the same time.
    """
    with transaction.atomic():
        voucher = Voucher.objects.select_for_update().get(pk=voucher.pk)
        if not voucher.limit:
            VoucherReservation.objects.filter(cart=cart).delete()
            return True
        if voucher.is_used_up(voucher.reserved_by_other_carts(cart)):
            VoucherReservation.objects.filter(cart=cart, voucher=voucher).delete()
            return False
        VoucherReservation.objects.update_or_create(cart=cart, defaults={"voucher": voucher, "created": timezone.now()})
    return True


def release_voucher_reservation(request: HttpRequest) -> None:
    """Delete the voucher reservation of the customer's cart, if it holds one, so other customers can use the voucher.

    Only for removing or changing the voucher (``delete_voucher``; ``set_voucher`` replaces the reservation itself).
    A payment module must not call it when the customer cancels the payment at the provider: the customer is back in
    the shop with the voucher still entered and keeps its reservation.
    """
    from lfs.cart.utils import get_cart

    cart = get_cart(request)
    if cart is not None:
        VoucherReservation.objects.filter(cart=cart).delete()


def redeem_voucher(voucher: Voucher, cart: "Cart") -> bool:
    """Count one use of ``voucher`` for the order of ``cart`` and return whether it was counted.

    When the cart holds a reservation of the voucher (the customer paid at a provider) the use is always counted, even
    beyond the limit, and the reservation is deleted. Otherwise ``Voucher.redeem`` counts it only while a use is left.
    """
    if VoucherReservation.objects.filter(cart=cart, voucher=voucher).delete()[0]:
        Voucher.objects.filter(pk=voucher.pk).update(used_amount=F("used_amount") + 1, last_used_date=timezone.now())
        return True
    return voucher.redeem()
