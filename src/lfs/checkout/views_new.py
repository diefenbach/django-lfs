import time
from copy import deepcopy

from django.contrib import messages
from django.db import transaction
from django.http import HttpRequest, HttpResponse, HttpResponseRedirect, JsonResponse
from django.shortcuts import render
from django.urls import reverse
from django.views.decorators.http import require_POST
from django.utils.translation import gettext as _

import lfs
import lfs.cart.utils
import lfs.payment.utils
import lfs.shipping.utils
from lfs.addresses.utils import AddressManagement
from lfs.checkout.settings import CHECKOUT_TYPE_AUTH
from lfs.customer.models import Customer
from lfs.checkout.views import (
    cart_inline,
    has_nothing_to_check_out,
    payment_inline,
    shipping_inline,
    terms_confirmed,
    voucher_inline,
)
from lfs.voucher.models import Voucher
from lfs.voucher.settings import MESSAGES
from lfs.voucher.utils import release_voucher_reservation, reserve_voucher_for_cart, set_current_voucher_number
from lfs.settings import lfs_setting


def copy_address(address):
    """
    Copy an address object and return a new object with the same data.
    """
    shipping_address = deepcopy(address)
    shipping_address.id = None
    shipping_address.pk = None
    shipping_address.save()
    return shipping_address


def addresses(request: HttpRequest, template_name: str = "lfs/checkout/new_addresses.html") -> HttpResponse:
    """
    This is the first page of the checkout process, where the customer has to enter his invoice and shipping address.
    Without items in the cart it sends the customer to the cart and stores no address.
    """
    if has_nothing_to_check_out(request):
        return HttpResponseRedirect(reverse("lfs_cart"))

    customer = lfs.customer.utils.get_or_create_customer(request)
    invoice_address = customer.selected_invoice_address
    shipping_address = customer.selected_shipping_address
    shop = lfs.core.utils.get_default_shop(request)

    initial_address = {}

    if request.user.is_anonymous:
        if shop.checkout_type == CHECKOUT_TYPE_AUTH:
            return HttpResponseRedirect(reverse("lfs_checkout_login"))
    else:
        initial_address["email"] = request.user.email

    begin_checkout_tracking = None

    if request.method == "POST":
        iam = AddressManagement(customer, invoice_address, "invoice", request.POST, initial=initial_address)

        if request.POST.get("no_shipping", "") == "on":
            sam = AddressManagement(customer, shipping_address, "shipping", request.POST, initial=initial_address)
            if iam.is_valid() and sam.is_valid():
                iam.save()
                sam.save()
                customer.selected_invoice_address = iam.address
                customer.selected_shipping_address = sam.address
                customer.save()
                return HttpResponseRedirect(reverse("lfs_checkout_payment_and_shipping"))
        else:
            sam = AddressManagement(customer, shipping_address, "shipping", initial=initial_address)
            if iam.is_valid():
                iam.save()
                customer.selected_invoice_address = iam.address
                customer.selected_shipping_address = copy_address(iam.address)
                customer.save()
                return HttpResponseRedirect(reverse("lfs_checkout_payment_and_shipping"))

    else:
        if request.user.is_anonymous:
            if shop.checkout_type == CHECKOUT_TYPE_AUTH:
                return HttpResponseRedirect(reverse("lfs_checkout_login"))
        else:
            initial_address["email"] = request.user.email

        customer = lfs.customer.utils.get_or_create_customer(request)

        invoice_address = customer.selected_invoice_address
        shipping_address = customer.selected_shipping_address

        iam = AddressManagement(customer, invoice_address, "invoice", initial=initial_address)
        sam = AddressManagement(customer, shipping_address, "shipping", initial=initial_address)

        # The checkout dispatcher stores the snapshot once per checkout; reloads and back links find none.
        begin_checkout_tracking = request.session.pop("begin_checkout_tracking", None)

    return render(
        request,
        template_name,
        {
            "invoice_address_inline": iam.render(request),
            "shipping_address_inline": sam.render(request),
            "no_shipping": request.POST.get("no_shipping", "") == "on",
            "begin_checkout_tracking": begin_checkout_tracking,
        },
    )


def store_shipping_payment_tracking(request) -> None:
    """Store a cart snapshot with the chosen shipping and payment method for add_shipping_info/add_payment_info.

    The check-and-pay step shows it once; without items in the cart nothing is stored.
    """
    cart = lfs.cart.utils.get_cart(request)
    snapshot = lfs.cart.utils.cart_items_to_tracking_snapshot(request, list(cart.get_items()) if cart else [])
    if snapshot is None:
        return
    shipping_method = lfs.shipping.utils.get_selected_shipping_method(request)
    payment_method = lfs.payment.utils.get_selected_payment_method(request)
    snapshot["shipping_method"] = shipping_method.name if shipping_method else None
    snapshot["payment_method"] = payment_method.name if payment_method else None
    request.session["shipping_payment_tracking"] = snapshot


def payment_and_delivery(
    request: HttpRequest, template_name: str = "lfs/checkout/new_payment_and_shipping.html"
) -> HttpResponse:
    """The checkout step where the customer chooses shipping and payment method; without items in the cart it sends
    the customer to the cart.

    On GET the customer's methods are first replaced by valid ones if the cart or the addresses changed since they
    were chosen (e.g. another country), so a valid method is preselected; this saves the customer.
    """
    if has_nothing_to_check_out(request):
        return HttpResponseRedirect(reverse("lfs_cart"))

    if request.method == "POST":
        store_shipping_payment_tracking(request)
        return HttpResponseRedirect(reverse("lfs_checkout_check_and_pay"))
    else:
        customer = lfs.customer.utils.get_or_create_customer(request)
        lfs.shipping.utils.update_to_valid_shipping_method(request, customer, save=True)
        lfs.payment.utils.update_to_valid_payment_method(request, customer, save=True)
        return render(
            request,
            template_name,
            {
                "shipping_inline": shipping_inline(request),
                "payment_inline": payment_inline(request, form=None),
            },
        )


def missing_checkout_step(request: HttpRequest, customer: Customer) -> str | None:
    """Returns the URL of the first checkout step the customer has not completed (the login a shop requiring an
    account asks for, or the invoice and shipping address), or None when the order can be placed."""
    shop = lfs.core.utils.get_default_shop(request)
    if request.user.is_anonymous and shop.checkout_type == CHECKOUT_TYPE_AUTH:
        return reverse("lfs_checkout_login")
    invoice = AddressManagement(customer, customer.selected_invoice_address, "invoice")
    shipping = AddressManagement(customer, customer.selected_shipping_address, "shipping")
    if not (invoice.is_complete() and shipping.is_complete()):
        return reverse("lfs_checkout_addresses")
    return None


def check_and_pay(request: HttpRequest, template_name: str = "lfs/checkout/new_check_and_pay.html") -> HttpResponse:
    """The last checkout step, where the customer reviews the order and places it; without items in the cart it sends
    the customer to the cart and places no order (with a message when the order form was sent).

    A customer who skipped a step (the login or the addresses) is sent to it. Before the page is shown or the order
    placed, the customer's shipping and payment method are replaced by valid ones if they are no longer valid (e.g.
    for a new address, saving the customer); then the page is shown again with a message instead of placing the
    order, so the customer sees the new method and price.

    A form sent again after the order (the order's id still in the session) finds no cart and goes on to
    process_payment, which sends the customer to the thank-you page of the first order.
    """
    sent_again_after_order = (
        request.method == "POST" and "order" in request.session and lfs.cart.utils.get_cart(request) is None
    )
    if has_nothing_to_check_out(request) and not sent_again_after_order:
        if request.method == "POST":
            messages.error(request, _("Your cart is empty, no order has been placed."))
            return HttpResponseRedirect(reverse("lfs_cart"))
        return HttpResponseRedirect(reverse("lfs_cart"))

    customer = lfs.customer.utils.get_or_create_customer(request)
    if not sent_again_after_order:
        missing_step = missing_checkout_step(request, customer)
        if missing_step:
            return HttpResponseRedirect(missing_step)

        chosen = (customer.selected_shipping_method_id, customer.selected_payment_method_id)
        lfs.shipping.utils.update_to_valid_shipping_method(request, customer, save=True)
        lfs.payment.utils.update_to_valid_payment_method(request, customer, save=True)
        valid = (customer.selected_shipping_method_id, customer.selected_payment_method_id)
        # No method chosen (None) means the default, which the page shows anyway: no change to tell.
        if any(old is not None and old != new for old, new in zip(chosen, valid)):
            messages.warning(request, _("Your shipping or payment method has been changed, please check your order."))
            return HttpResponseRedirect(reverse("lfs_checkout_check_and_pay"))

    invoice_address = customer.selected_invoice_address
    shipping_address = customer.selected_shipping_address
    CheckoutFormClass = lfs.core.utils.import_symbol(lfs_setting("LFS_ONE_PAGE_CHECKOUT_FORM"))

    if request.method == "POST":
        checkout_form = CheckoutFormClass(request.POST)
        form_valid = checkout_form.is_valid()
        if terms_confirmed(request, checkout_form) and form_valid:
            return lfs.payment.utils.process_payment(request)
    else:
        checkout_form = CheckoutFormClass()

    return render(
        request,
        template_name,
        {
            "invoice_address": invoice_address,
            "shipping_address": shipping_address,
            "cart": lfs.cart.utils.get_cart(request),
            "customer": customer,
            "payment_method": customer.selected_payment_method,
            "shipping_method": customer.selected_shipping_method,
            "cart_inline": cart_inline(request),
            "voucher_inline": voucher_inline(request),
            "checkout_form": checkout_form,
            "shipping_payment_tracking": request.session.pop("shipping_payment_tracking", None),
        },
    )


# Against guessing voucher numbers: a session may enter this many refused numbers within the window.
MAX_REFUSED_VOUCHERS = 10
REFUSED_VOUCHERS_WINDOW = 3600  # seconds


def _recent_refused_vouchers(request: HttpRequest) -> list[float]:
    """Return the times (Unix seconds) of the session's refused voucher numbers within the window."""
    since = time.time() - REFUSED_VOUCHERS_WINDOW
    return [t for t in request.session.get("refused_vouchers", []) if t > since]


@transaction.atomic
def set_voucher(request: HttpRequest) -> JsonResponse:
    """Applies the voucher with the posted number to the cart, if it is effective, and returns the updated cart and
    voucher snippets with a message in the shop's language as JSON.

    A voucher with a usage limit is reserved for the cart when it is applied (``reserve_voucher_for_cart``), which
    releases the reservation of the voucher entered before; it is refused as used up when its uses and the active
    reservations of other carts reach its limit (as used when the counted uses alone reach it, otherwise as reserved
    at the moment). Without a cart every number is refused. Each refused number (unknown, not effective or used up)
    is counted in the session; after ``MAX_REFUSED_VOUCHERS`` within an hour every number is refused without being
    looked up until the oldest of them is an hour old. Locks the cart (see ``lfs.cart.utils.lock_cart``).
    """
    voucher_number = request.POST.get("voucher")
    cart = lfs.cart.utils.get_cart(request)
    cart = cart and lfs.cart.utils.lock_cart(cart)
    refused = _recent_refused_vouchers(request)

    if len(refused) >= MAX_REFUSED_VOUCHERS:
        is_valid_voucher = False
        message = _("Too many invalid voucher numbers have been entered. Please try again later.")
    else:
        try:
            voucher = Voucher.objects.get(number=voucher_number)
        except Voucher.DoesNotExist:
            is_valid_voucher = False
            message = MESSAGES[6]
        else:
            if cart is None:
                is_valid_voucher, message = False, MESSAGES[5]
            else:
                is_valid_voucher, message = voucher.is_effective(request, cart)
            if is_valid_voucher and not reserve_voucher_for_cart(voucher, cart):
                # Another cart reserved the last use since the check, or an order counted it.
                voucher.refresh_from_db(fields=["used_amount"])
                is_valid_voucher, message = False, MESSAGES[2] if voucher.is_used_up() else MESSAGES[7]

        if is_valid_voucher:
            set_current_voucher_number(request, voucher_number)
        else:
            refused.append(time.time())
        request.session["refused_vouchers"] = refused

    return JsonResponse(
        {
            "cart": cart_inline(request),
            "voucher_inline": voucher_inline(request),
            "is_valid_voucher": is_valid_voucher,
            "message": message,
        }
    )


@require_POST
@transaction.atomic
def delete_voucher(request: HttpRequest) -> JsonResponse:
    """Removes the voucher from the customer's session and returns the updated cart and voucher snippets as JSON.

    POST only (405 otherwise), so a link or image on a foreign page cannot remove it. Releases the voucher's
    reservation, if the cart holds one, with the cart locked (see ``lfs.cart.utils.lock_cart``).
    """
    cart = lfs.cart.utils.get_cart(request)
    if cart is not None:
        lfs.cart.utils.lock_cart(cart)
    release_voucher_reservation(request)
    set_current_voucher_number(request, "")

    return JsonResponse(
        {
            "cart": cart_inline(request),
            "voucher_inline": voucher_inline(request),
        }
    )
