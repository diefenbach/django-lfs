from copy import deepcopy
import json

from django.conf import settings
from django.contrib.auth.models import User
from django.urls import reverse
from django import forms
from django.http import HttpRequest, HttpResponse
from django.http import HttpResponseRedirect
from django.shortcuts import render
from django.template.loader import render_to_string
from django.utils.translation import gettext_lazy as _

import lfs.core.utils
import lfs.discounts.utils
import lfs.order.utils
import lfs.payment.settings
import lfs.payment.utils
import lfs.shipping.utils
import lfs.voucher.utils
from lfs.addresses.settings import CHECKOUT_NOT_REQUIRED_ADDRESS
from lfs.addresses.utils import AddressManagement
from lfs.cart import utils as cart_utils
from lfs.checkout.settings import CHECKOUT_TYPE_ANON, CHECKOUT_TYPE_AUTH, ONE_PAGE_CHECKOUT_FORM
from lfs.core.models import Country
from lfs.customer import utils as customer_utils
from lfs.customer.forms import CreditCardForm, CustomerAuthenticationForm, BankAccountForm
from lfs.customer.settings import REGISTER_FORM
from lfs.payment.models import PaymentMethod
from lfs.voucher.models import Voucher


def login(request, template_name="lfs/checkout/login.html"):
    """Displays a form to login or register/login the user within the check out
    process.

    The form's post request goes to lfs.customer.views.login where all the logic
    happens - see there for more.
    """
    # If the user is already authenticate we don't want to show this view at all
    if request.user.is_authenticated:
        return HttpResponseRedirect(reverse("lfs_checkout"))

    shop = lfs.core.utils.get_default_shop(request)

    # If only anonymous checkout allowed we don't want to show this view at all.
    if shop.checkout_type == CHECKOUT_TYPE_ANON:
        return HttpResponseRedirect(reverse("lfs_checkout"))

    # Using Djangos default AuthenticationForm
    login_form = CustomerAuthenticationForm()
    RegisterForm = lfs.core.utils.import_symbol(REGISTER_FORM)
    register_form = RegisterForm()

    if request.POST.get("action") == "login":
        login_form = CustomerAuthenticationForm(data=request.POST)
        login_form.fields["username"].label = _("E-Mail")
        if login_form.is_valid():
            # Store the "old" session to be able to merge the carts after login
            request.session["anonymous_session_key"] = request.session.session_key

            from django.contrib.auth import login

            login(request, login_form.get_user())

            # Manually trigger cart merge
            cart_utils.update_cart_after_login(request)
            customer_utils.update_customer_after_login(request)

            return lfs.core.utils.set_message_cookie(
                reverse("lfs_checkout_addresses"), msg=_("You have been logged in.")
            )

    elif request.POST.get("action") == "register":
        register_form = RegisterForm(data=request.POST)
        if register_form.is_valid():
            email = register_form.data.get("email")
            password = register_form.data.get("password_1")

            # Create user
            user = User.objects.create_user(username=email, email=email, password=password)

            # Notify
            lfs.core.signals.customer_added.send(sender=user)

            # Store the "old" session to be able to merge the carts after login
            request.session["anonymous_session_key"] = request.session.session_key

            # Log in user (no need to authenticate, we just created the user). With more than one authentication
            # backend configured, as in LFS's default settings, login() needs to be told which one.
            from django.contrib.auth import login

            login(request, user, backend="django.contrib.auth.backends.ModelBackend")

            # Manually trigger cart merge since user_logged_in signal won't fire
            # when calling login() directly without authenticate()
            cart_utils.update_cart_after_login(request)
            customer_utils.update_customer_after_login(request)

            return lfs.core.utils.set_message_cookie(
                reverse("lfs_checkout_addresses"), msg=_("You have been registered and logged in.")
            )

    return render(
        request,
        template_name,
        {
            "login_form": login_form,
            "register_form": register_form,
            "anonymous_checkout": shop.checkout_type != CHECKOUT_TYPE_AUTH,
        },
    )


def store_begin_checkout_tracking(request):
    """
    Store a tracker-neutral cart snapshot for begin_checkout on the addresses step.
    """
    cart = cart_utils.get_cart(request)
    if cart is None:
        return
    cart_items = list(cart.get_items())
    if not cart_items:
        return
    snapshot = cart_utils.cart_items_to_tracking_snapshot(request, cart_items)
    if snapshot:
        request.session["begin_checkout_tracking"] = snapshot


def checkout_dispatcher(request):
    """Dispatcher to display the correct checkout form"""
    shop = lfs.core.utils.get_default_shop(request)
    cart = cart_utils.get_cart(request)

    if cart is None or not cart.get_items():
        return empty_page_checkout(request)

    store_begin_checkout_tracking(request)

    if request.user.is_authenticated or shop.checkout_type == CHECKOUT_TYPE_ANON:
        return HttpResponseRedirect(reverse("lfs_checkout_addresses"))
    else:
        return HttpResponseRedirect(reverse("lfs_checkout_login"))


def cart_inline(request, template_name="lfs/checkout/checkout_cart_inline.html"):
    """Displays the cart items of the checkout page.

    Factored out to be reusable for the starting request (which renders the
    whole checkout page and subsequent ajax requests which refresh the
    cart items.
    """
    cart = cart_utils.get_cart(request)

    # Shipping
    selected_shipping_method = lfs.shipping.utils.get_selected_shipping_method(request)
    shipping_costs = lfs.shipping.utils.get_shipping_costs(request, selected_shipping_method)

    # Payment
    selected_payment_method = lfs.payment.utils.get_selected_payment_method(request)
    payment_costs = lfs.payment.utils.get_payment_costs(request, selected_payment_method)

    # Cart costs
    cart_price = 0
    cart_tax = 0
    if cart is not None:
        cart_price = cart.get_price_gross(request) + shipping_costs["price_gross"] + payment_costs["price_gross"]
        cart_tax = cart.get_tax(request) + shipping_costs["tax"] + payment_costs["tax"]

    # get voucher data (if voucher exists)
    voucher_data = lfs.voucher.utils.get_voucher_data(request, cart)

    # get discounts data
    discounts_data = lfs.discounts.utils.get_discounts_data(request)

    # calculate total value of discounts and voucher that sum up
    summed_up_value = discounts_data["summed_up_value"]
    if voucher_data["sums_up"]:
        summed_up_value += voucher_data["voucher_value"]

    # initialize discounts with summed up discounts
    use_voucher = voucher_data["voucher"] is not None
    discounts = discounts_data["summed_up_discounts"]
    if voucher_data["voucher_value"] > summed_up_value or discounts_data["max_value"] > summed_up_value:
        # use not summed up value
        if voucher_data["voucher_value"] > discounts_data["max_value"]:
            # use voucher only
            discounts = []
        else:
            # use discount only
            discounts = discounts_data["max_discounts"]
            use_voucher = False

    for discount in discounts:
        cart_price -= discount["price_gross"]
        cart_tax -= discount["tax"]

    if use_voucher:
        cart_price -= voucher_data["voucher_value"]
        cart_tax -= voucher_data["voucher_tax"]

    if cart_price < 0:
        cart_price = 0
    if cart_tax < 0:
        cart_tax = 0

    cart_items = []
    if cart:
        for cart_item in cart.get_items():
            product = cart_item.product
            quantity = product.get_clean_quantity(cart_item.amount)
            cart_items.append(
                {
                    "obj": cart_item,
                    "quantity": quantity,
                    "product": product,
                    "product_price_net": cart_item.get_price_net(request),
                    "product_price_gross": cart_item.get_price_gross(request),
                    "product_tax": cart_item.get_tax(request),
                }
            )

    return render_to_string(
        template_name,
        request=request,
        context={
            "cart": cart,
            "cart_items": cart_items,
            "cart_price": cart_price,
            "cart_tax": cart_tax,
            "display_voucher": use_voucher,
            "discounts": discounts,
            "voucher_value": voucher_data["voucher_value"],
            "voucher_tax": voucher_data["voucher_tax"],
            "shipping_costs": shipping_costs,
            "payment_price": payment_costs["price_gross"],
            "payment_costs": payment_costs,
            "selected_shipping_method": selected_shipping_method,
            "selected_payment_method": selected_payment_method,
            "voucher_number": voucher_data["voucher_number"],
            "voucher_message": voucher_data["voucher_message"],
        },
    )


def terms_confirmed(request: HttpRequest, checkout_form: forms.Form) -> bool:
    """Return whether the customer may order as far as the terms and conditions are concerned.

    True if the shop does not ask for a confirmation or the POST data contains ``confirm_toc``. Otherwise adds the
    error ``confirm_toc`` to ``checkout_form``, which the checkout templates show next to the checkbox.
    """
    if not lfs.core.utils.get_default_shop(request).confirm_toc or "confirm_toc" in request.POST:
        return True
    # A list like every form error; add_error() is not possible, the form has no field confirm_toc.
    checkout_form.errors["confirm_toc"] = checkout_form.error_class([_("Please confirm our terms and conditions")])
    return False


def one_page_checkout(request, template_name="lfs/checkout/one_page_checkout.html"):
    """
    One page checkout form.
    """
    OnePageCheckoutForm = lfs.core.utils.import_symbol(ONE_PAGE_CHECKOUT_FORM)

    cart = lfs.cart.utils.get_cart(request)
    if cart is None:
        return HttpResponseRedirect(reverse("lfs_cart"))

    initial_address = {}
    shop = lfs.core.utils.get_default_shop(request)
    if request.user.is_anonymous:
        if shop.checkout_type == CHECKOUT_TYPE_AUTH:
            return HttpResponseRedirect(reverse("lfs_checkout_login"))
    else:
        initial_address["email"] = request.user.email

    customer = lfs.customer.utils.get_or_create_customer(request)

    invoice_address = customer.selected_invoice_address
    shipping_address = customer.selected_shipping_address
    bank_account = customer.selected_bank_account
    credit_card = customer.selected_credit_card

    if request.method == "POST":
        checkout_form = OnePageCheckoutForm(data=request.POST)
        iam = AddressManagement(customer, invoice_address, "invoice", request.POST, initial=initial_address)
        sam = AddressManagement(customer, shipping_address, "shipping", request.POST, initial=initial_address)
        bank_account_form = BankAccountForm(instance=bank_account, data=request.POST)
        credit_card_form = CreditCardForm(instance=credit_card, data=request.POST, prefix="credit_card")

        toc = terms_confirmed(request, checkout_form)

        # Prevent checkout if voucher is not valid (any more)
        voucher_number = request.POST.get("voucher")
        if voucher_number:
            try:
                voucher = Voucher.objects.get(number=voucher_number)
            except Voucher.DoesNotExist:
                is_valid_voucher = False
            else:
                is_valid_voucher = voucher.is_effective(request, cart)[0]
        else:
            is_valid_voucher = True

        if (
            is_valid_voucher
            and checkout_form.is_valid()
            and bank_account_form.is_valid()
            and iam.is_valid()
            and sam.is_valid()
            and toc
        ):
            if CHECKOUT_NOT_REQUIRED_ADDRESS == "shipping":
                iam.save()
                if request.POST.get("no_shipping", "") == "on":
                    # If the shipping address is given then save it.
                    sam.save()
                else:
                    # If the shipping address is not given, the invoice address is copied.
                    if customer.selected_invoice_address:
                        if customer.selected_shipping_address:
                            # it might be possible that shipping and invoice addresses are same object
                            if customer.selected_shipping_address.pk != customer.selected_invoice_address.pk:
                                customer.selected_shipping_address.delete()
                        shipping_address = deepcopy(customer.selected_invoice_address)
                        shipping_address.id = None
                        shipping_address.pk = None
                        shipping_address.save()
                        customer.selected_shipping_address = shipping_address
            else:
                sam.save()
                if request.POST.get("no_invoice", "") == "":
                    iam.save()
                else:
                    if customer.selected_shipping_address:
                        if customer.selected_invoice_address:
                            # it might be possible that shipping and invoice addresses are same object
                            if customer.selected_invoice_address.pk != customer.selected_shipping_address.pk:
                                customer.selected_invoice_address.delete()
                        invoice_address = deepcopy(customer.selected_shipping_address)
                        invoice_address.id = None
                        invoice_address.pk = None
                        invoice_address.save()
                        customer.selected_invoice_address = invoice_address

            customer.sync_selected_to_default_addresses()

            # Save payment method
            customer.selected_payment_method_id = request.POST.get("payment_method")

            # Save bank account
            if (
                customer.selected_payment_method_id
                and int(customer.selected_payment_method_id) == lfs.payment.settings.PM_BANK
            ):
                customer.selected_bank_account = bank_account_form.save()

            # Save credit card
            if (
                customer.selected_payment_method_id
                and int(customer.selected_payment_method_id) == lfs.payment.settings.PM_CREDIT_CARD
            ):
                customer.selected_credit_card = credit_card_form.save()

            customer.save()

            # process the payment method
            return lfs.payment.utils.process_payment(request)

    else:
        checkout_form = OnePageCheckoutForm()
        iam = AddressManagement(customer, invoice_address, "invoice", initial=initial_address)
        sam = AddressManagement(customer, shipping_address, "shipping", initial=initial_address)
        bank_account_form = BankAccountForm(instance=bank_account)
        credit_card_form = CreditCardForm(instance=credit_card, prefix="credit_card")

    # Payment
    try:
        selected_payment_method_id = request.POST.get("payment_method")
        selected_payment_method = PaymentMethod.objects.get(pk=selected_payment_method_id)
    except PaymentMethod.DoesNotExist:
        selected_payment_method = lfs.payment.utils.get_selected_payment_method(request)

    valid_payment_methods = lfs.payment.utils.get_valid_payment_methods(request)
    display_bank_account = any([pm.type == lfs.payment.settings.PM_BANK for pm in valid_payment_methods])
    display_credit_card = any([pm.type == lfs.payment.settings.PM_CREDIT_CARD for pm in valid_payment_methods])

    return render(
        request,
        template_name,
        {
            "checkout_form": checkout_form,
            "bank_account_form": bank_account_form,
            "credit_card_form": credit_card_form,
            "invoice_address_inline": iam.render(request),
            "shipping_address_inline": sam.render(request),
            "shipping_inline": shipping_inline(request),
            "payment_inline": payment_inline(request, bank_account_form),
            "selected_payment_method": selected_payment_method,
            "display_bank_account": display_bank_account,
            "display_credit_card": display_credit_card,
            "voucher_number": lfs.voucher.utils.get_current_voucher_number(request),
            "cart_inline": cart_inline(request),
            "settings": settings,
        },
    )


def empty_page_checkout(request, template_name="lfs/checkout/empty_page_checkout.html"):
    """ """
    return render(
        request,
        template_name,
        {
            "shopping_url": reverse("lfs_shop_view"),
        },
    )


def thank_you(request, template_name="lfs/checkout/thank_you_page.html"):
    """Displays a thank you page ot the customer"""
    from lfs.order.utils import order_to_tracking_snapshot

    order = request.session.pop("order", None)
    if "voucher" in request.session:
        del request.session["voucher"]
    order_tracking = order_to_tracking_snapshot(order) if order else None
    return render(
        request,
        template_name,
        {
            "order": order,
            "order_tracking": order_tracking,
        },
    )


def payment_inline(request, form, template_name="lfs/checkout/payment_inline.html"):
    """Displays the selectable payment methods of the checkout page.

    Factored out to be reusable for the starting request (which renders the
    whole checkout page and subsequent ajax requests which refresh the
    selectable payment methods.

    Passing the form to be able to display payment forms within the several
    payment methods, e.g. credit card form.
    """
    selected_payment_method = lfs.payment.utils.get_selected_payment_method(request)
    valid_payment_methods = lfs.payment.utils.get_valid_payment_methods(request)

    return render_to_string(
        template_name,
        request=request,
        context={
            "payment_methods": valid_payment_methods,
            "selected_payment_method": selected_payment_method,
            "form": form,
        },
    )


def shipping_inline(request, template_name="lfs/checkout/shipping_inline.html"):
    """Displays the selectable shipping methods of the checkout page.

    Factored out to be reusable for the starting request (which renders the
    whole checkout page and subsequent ajax requests which refresh the
    selectable shipping methods.
    """
    selected_shipping_method = lfs.shipping.utils.get_selected_shipping_method(request)
    shipping_methods = lfs.shipping.utils.get_valid_shipping_methods(request)

    return render_to_string(
        template_name,
        request=request,
        context={
            "shipping_methods": shipping_methods,
            "selected_shipping_method": selected_shipping_method,
        },
    )


def check_voucher(request):
    """ """
    voucher_number = lfs.voucher.utils.get_current_voucher_number(request)
    lfs.voucher.utils.set_current_voucher_number(request, voucher_number)

    result = json.dumps({"html": (("#cart-inline", cart_inline(request)),)})

    return HttpResponse(result, content_type="application/json")


def changed_checkout(request):
    """ """
    OnePageCheckoutForm = lfs.core.utils.import_symbol(ONE_PAGE_CHECKOUT_FORM)
    form = OnePageCheckoutForm()
    customer = customer_utils.get_or_create_customer(request)
    _save_customer(request, customer)
    _save_country(request, customer)

    result = json.dumps(
        {
            "shipping": shipping_inline(request),
            "payment": payment_inline(request, form),
            "cart": cart_inline(request),
        }
    )

    return HttpResponse(result, content_type="application/json")


def changed_invoice_country(request):
    """
    Refreshes the invoice address form, after the invoice country has been
    changed.
    """
    customer = lfs.customer.utils.get_or_create_customer(request)
    address = customer.selected_invoice_address
    country_iso = request.POST.get("invoice-country")
    if address and country_iso:
        address.country = Country.objects.get(code=country_iso.lower())
        address.save()
        customer.sync_selected_to_default_invoice_address()

    am = AddressManagement(customer, address, "invoice")
    result = json.dumps(
        {
            "invoice_address": am.render(request, country_iso),
        }
    )

    return HttpResponse(result, content_type="application/json")


def changed_shipping_country(request):
    """
    Refreshes the shipping address form, after the shipping country has been
    changed.
    """
    customer = lfs.customer.utils.get_or_create_customer(request)
    address = customer.selected_shipping_address
    country_iso = request.POST.get("shipping-country")
    if address:
        address.country = Country.objects.get(code=country_iso.lower())
        address.save()
        customer.sync_selected_to_default_shipping_address()

    am = AddressManagement(customer, address, "shipping")
    result = json.dumps(
        {
            "shipping_address": am.render(request, country_iso),
        }
    )

    return HttpResponse(result, content_type="application/json")


def voucher_inline(request):
    """ """
    return render_to_string(
        "lfs/checkout/voucher_inline.html",
        request=request,
        context={
            "voucher_number": lfs.voucher.utils.get_current_voucher_number(request),
        },
    )


def _save_country(request, customer):
    """ """
    # Update country for address that is marked as 'same as invoice' or 'same as shipping'
    if CHECKOUT_NOT_REQUIRED_ADDRESS == "shipping":
        # Without a different shipping address (no_shipping), the order is shipped to the invoice address.
        country_iso = request.POST.get("shipping-country", None)

        if request.POST.get("no_shipping") != "on":
            country_iso = request.POST.get("invoice-country", None)

        if country_iso is not None:
            country = Country.objects.get(code=country_iso.lower())
            if customer.selected_shipping_address:
                customer.selected_shipping_address.country = country
                customer.selected_shipping_address.save()
            customer.selected_country = country
            customer.save()

            customer.sync_selected_to_default_shipping_address()

            lfs.shipping.utils.update_to_valid_shipping_method(request, customer)
            lfs.payment.utils.update_to_valid_payment_method(request, customer)
            customer.save()
    else:
        # update invoice address if 'same as shipping' address option is set and shipping address was changed
        if request.POST.get("no_invoice") == "on":
            country_iso = request.POST.get("shipping-country", None)
            if country_iso is not None:
                country = Country.objects.get(code=country_iso.lower())
                if customer.selected_invoice_address:
                    customer.selected_invoice_address.country = country
                    customer.selected_invoice_address.save()
            customer.sync_selected_to_default_invoice_address()


def _save_customer(request, customer):
    """ """
    shipping_method = request.POST.get("shipping-method")
    customer.selected_shipping_method_id = shipping_method

    payment_method = request.POST.get("payment_method")
    customer.selected_payment_method_id = payment_method

    customer.save()

    lfs.shipping.utils.update_to_valid_shipping_method(request, customer)
    lfs.payment.utils.update_to_valid_payment_method(request, customer)
    customer.save()
