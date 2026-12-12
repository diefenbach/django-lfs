# python imports
import datetime
from urllib.parse import urlparse

# django imports
from django.contrib import messages
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import PasswordChangeForm
from django.contrib.auth.models import User
from django.http import HttpRequest, HttpResponse, HttpResponseRedirect
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.shortcuts import get_object_or_404
from django.shortcuts import render
from django.utils.translation import gettext_lazy as _
from django.views.decorators.http import require_POST

# lfs imports
import lfs
import lfs.core.utils
from lfs.addresses.utils import AddressManagement
from lfs.cart import utils as cart_utils
from lfs.customer import utils as customer_utils
from lfs.customer.forms import EmailForm, CustomerAuthenticationForm
from lfs.order.models import Order
from lfs.settings import lfs_setting


def _safe_next(request: HttpRequest) -> str:
    """Returns the posted ``next`` URL if it stays in this shop, otherwise the start page.

    Uses Django's own check, so that URLs like ``https:evil.example`` or ``//evil.example``, which browsers open as
    another site, are refused.
    """
    redirect_to = request.POST.get("next")
    if redirect_to and url_has_allowed_host_and_scheme(
        redirect_to, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        return redirect_to
    return reverse("lfs_shop_view")


def login(request: HttpRequest, template_name: str = "lfs/customer/login.html") -> HttpResponse:
    """Custom view to login or register/login a user.

    The reason to use a custom login method are:

      * validate checkout type
      * integration of register and login form

    It uses Django's standard AuthenticationForm, though.
    """
    # shop = lfs.core.utils.get_default_shop(request)

    # If only anonymous checkout is allowed this view doesn't exists :)
    # if shop.checkout_type == CHECKOUT_TYPE_ANON:
    #     raise Http404()

    login_form = CustomerAuthenticationForm()
    login_form.fields["username"].label = _("E-Mail")

    RegisterForm = lfs.core.utils.import_symbol(lfs_setting("LFS_REGISTER_FORM"))
    register_form = RegisterForm()

    if request.POST.get("action") == "login":
        login_form = CustomerAuthenticationForm(data=request.POST)
        login_form.fields["username"].label = _("E-Mail")

        if login_form.is_valid():
            redirect_to = _safe_next(request)

            # Store the "old" session to be able to merge the carts after login
            request.session["anonymous_session_key"] = request.session.session_key

            from django.contrib.auth import login

            login(request, login_form.get_user())

            cart_utils.update_cart_after_login(request)
            customer_utils.update_customer_after_login(request)

            messages.success(request, _("You have been logged in."))
            return HttpResponseRedirect(redirect_to)

    elif request.POST.get("action") == "register":
        register_form = RegisterForm(data=request.POST)
        if register_form.is_valid():
            email = register_form.data.get("email")
            password = register_form.data.get("password_1")

            # Create user
            user = User.objects.create_user(username=email, email=email, password=password)

            # Create customer
            customer = customer_utils.get_or_create_customer(request)
            customer.user = user
            customer.save()

            # Notify
            lfs.core.signals.customer_added.send(sender=user)

            # Log in user
            from django.contrib.auth import authenticate

            user = authenticate(username=email, password=password)

            from django.contrib.auth import login

            login(request, user)

            cart_utils.update_cart_after_login(request)
            customer_utils.update_customer_after_login(request)

            redirect_to = _safe_next(request)

            messages.success(request, _("You have been registered and logged in."))
            return HttpResponseRedirect(redirect_to)

    # Get next_url
    next_url = (request.POST if request.method == "POST" else request.GET).get("next")
    if next_url is None:
        next_url = request.META.get("HTTP_REFERER")
    if next_url is None:
        next_url = reverse("lfs_shop_view")

    # Get just the path of the url. See django.contrib.auth.views.login for more
    next_url = urlparse(next_url)
    next_url = next_url[2]

    try:
        login_form_errors = login_form.errors["__all__"]
    except KeyError:
        login_form_errors = None

    return render(
        request,
        template_name,
        {
            "login_form": login_form,
            "login_form_errors": login_form_errors,
            "register_form": register_form,
            "next_url": next_url,
        },
    )


@require_POST
def logout(request: HttpRequest) -> HttpResponse:
    """Log the user out and redirect to the shop with a message.

    Only POST (with CSRF token) is accepted, any other method gets 405 like Django's own LogoutView: a GET could be
    sent by an <img> on a foreign page and log the customer out.
    """
    from django.contrib.auth import logout

    logout(request)

    messages.success(request, _("You have been logged out."))
    return HttpResponseRedirect(reverse("lfs_shop_view"))


@login_required
def orders(request, template_name="lfs/customer/orders.html"):
    """Displays the orders of the current user"""
    orders = Order.objects.filter(user=request.user)

    if request.method == "GET":
        date_filter = request.session.get("my-orders-date-filter")
    else:
        date_filter = request.POST.get("date-filter")
        if date_filter:
            request.session["my-orders-date-filter"] = date_filter
        else:
            try:
                del request.session["my-orders-date-filter"]
            except KeyError:
                pass
    try:
        date_filter = int(date_filter)
    except (ValueError, TypeError):
        date_filter = None
    else:
        now = datetime.datetime.now()
        start = now - datetime.timedelta(days=date_filter * 30)
        orders = orders.filter(created__gte=start)

    options = []
    for value in [1, 3, 6, 12]:
        selected = True if value == date_filter else False
        options.append(
            {
                "value": value,
                "selected": selected,
            }
        )

    return render(
        request, template_name, {"orders": orders, "options": options, "date_filter": date_filter, "current": "orders"}
    )


@login_required
def order(request, order_id, template_name="lfs/customer/order.html"):
    """ """
    orders = Order.objects.filter(user=request.user)
    order = get_object_or_404(Order, pk=order_id, user=request.user)

    return render(request, template_name, {"current_order": order, "orders": orders, "current": "orders"})


@login_required
def account(request, template_name="lfs/customer/account.html"):
    """Displays the main screen of the current user's account."""
    user = request.user

    return render(request, template_name, {"user": user, "current": "welcome"})


@login_required
def addresses(request: HttpRequest, template_name: str = "lfs/customer/addresses.html") -> HttpResponse:
    """
    Provides a form to edit addresses in my account.
    """
    customer = lfs.customer.utils.get_or_create_customer(request)

    if request.method == "POST":
        iam = AddressManagement(customer, customer.selected_invoice_address, "invoice", request.POST)
        sam = AddressManagement(customer, customer.selected_shipping_address, "shipping", request.POST)

        if iam.is_valid() and sam.is_valid():
            iam.save()
            sam.save()

            customer.sync_default_to_selected_addresses(force=True)

            messages.success(request, _("Your addresses have been saved."))
            return HttpResponseRedirect(reverse("lfs_my_addresses"))
        messages.error(request, _("An error has occured."))
    else:
        iam = AddressManagement(customer, customer.selected_invoice_address, "invoice")
        sam = AddressManagement(customer, customer.selected_shipping_address, "shipping")

    return render(
        request,
        template_name,
        {
            "shipping_address_inline": sam.render(request),
            "invoice_address_inline": iam.render(request),
            "current": "addresses",
        },
    )


@login_required
def email(request: HttpRequest, template_name: str = "lfs/customer/email.html") -> HttpResponse:
    """Saves the email address from the data form."""
    if request.method == "POST":
        email_form = EmailForm(initial={"email": request.user.email}, data=request.POST, user=request.user)
        if email_form.is_valid():
            # The e-mail is the login, as at the registration.
            request.user.username = email_form.cleaned_data["email"]
            request.user.email = email_form.cleaned_data["email"]
            request.user.save()
            messages.success(request, _("Your e-mail has been changed."))
            return HttpResponseRedirect(reverse("lfs_my_email"))
    else:
        email_form = EmailForm(initial={"email": request.user.email}, user=request.user)

    return render(request, template_name, {"email_form": email_form, "current": "email"})


@login_required
def password(request: HttpRequest, template_name: str = "lfs/customer/password.html") -> HttpResponse:
    """Changes the password of current user."""
    if request.method == "POST":
        form = PasswordChangeForm(request.user, request.POST)
        if form.is_valid():
            form.save()
            # Without this, Django logs the session out, as its password hash no longer matches.
            update_session_auth_hash(request, form.user)
            messages.success(request, _("Your password has been changed."))
            return HttpResponseRedirect(reverse("lfs_my_password"))
    else:
        form = PasswordChangeForm(request.user)

    return render(request, template_name, {"form": form, "current": "password"})
