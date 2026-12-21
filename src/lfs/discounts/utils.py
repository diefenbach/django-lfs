from decimal import Decimal

# discounts imports
from lfs.discounts.models import Discount


def get_valid_discounts(request, product=None):
    """Returns all valid discounts as a list."""
    discounts = []
    for discount in Discount.objects.filter(active=True):
        if discount.is_valid(request, product):
            discounts.append(
                {
                    "id": discount.id,
                    "name": discount.name,
                    "sku": discount.sku,
                    "price_net": discount.get_price_net(request, product),
                    "price_gross": discount.get_price_gross(request, product),
                    "tax": discount.get_tax(request, product),
                    "sums_up": discount.sums_up,
                }
            )

    return discounts


def get_discounts_data(request, product=None):
    """Calculate total value of discounts that sums up and find max discount that doesn't sum up.

    The values are Decimals: the net prices of the discounts, rounded to cents."""
    discounts = get_valid_discounts(request, product)

    summed_up_value = Decimal("0.00")
    max_value = Decimal("0.00")

    summed_up_discounts = []
    max_discount = None

    for discount in discounts:
        if discount["sums_up"]:
            summed_up_value += discount["price_net"]
            summed_up_discounts.append(discount)
        else:
            if max_value < discount["price_net"]:
                max_value = discount["price_net"]
                max_discount = discount

    return {
        "summed_up_discounts": summed_up_discounts,
        "max_discounts": [max_discount],
        "summed_up_value": summed_up_value,
        "max_value": max_value,
    }


def choose_discounts(voucher_data: dict, discounts_data: dict) -> tuple[list[dict], bool]:
    """Decide which discounts and whether the voucher the customer gets, and return both as (discounts, use_voucher).

    Takes the results of ``lfs.voucher.utils.get_voucher_data`` and ``get_discounts_data``. The customer gets
    whichever gives more: the sum of the discounts that sum up plus the voucher if it sums up, or the single largest
    discount or voucher that does not sum up. On a tie the sum wins, and a discount wins over a voucher of the same
    value. A voucher that does not sum up is never added to other discounts.
    """
    voucher_sums_up = voucher_data["voucher"] is not None and voucher_data["sums_up"]
    summed_up_value = discounts_data["summed_up_value"]
    if voucher_sums_up:
        summed_up_value += voucher_data["voucher_value"]
    single_voucher_value = Decimal("0.00") if voucher_sums_up else voucher_data["voucher_value"]

    if max(single_voucher_value, discounts_data["max_value"]) <= summed_up_value:
        return discounts_data["summed_up_discounts"], voucher_sums_up
    if single_voucher_value > discounts_data["max_value"]:
        return [], True
    return discounts_data["max_discounts"], False
