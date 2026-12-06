# python imports
import secrets

# lfs imports
from .models import VoucherOptions
from .settings import MESSAGES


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
    from .models import Voucher

    voucher_value = 0.0
    voucher_tax = 0.0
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
