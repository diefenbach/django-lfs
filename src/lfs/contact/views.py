"""The contact form and the page shown after it has been sent."""

from django.http import HttpRequest, HttpResponse, HttpResponseRedirect
from django.shortcuts import render
from django.urls import reverse
from django.utils.translation import gettext as _

import lfs.customer.utils
from lfs.catalog.models import Product
from lfs.contact.utils import send_contact_mail
from lfs.core.utils import import_symbol
from lfs.settings import lfs_setting


def contact_form(request: HttpRequest, template_name: str = "lfs/contact/contact_form.html") -> HttpResponse:
    """Displays the contact form of LFS and mails a valid message to the shop.

    The form class is the setting ``LFS_CONTACT_FORM``. A logged-in customer's name and e-mail are prefilled; with
    ``product_id`` the hidden subject asks for the availability of that active product. When the shop has no address to
    send the message to, the form is shown again with an error and the visitor's text.
    """
    contact_form = import_symbol(lfs_setting("LFS_CONTACT_FORM"))

    if request.method == "POST":
        form = contact_form(data=request.POST)
        if form.is_valid():
            if send_contact_mail(request, form):
                return HttpResponseRedirect(reverse("lfs_contact_form_sent"))
            form.add_error(None, _("Your message could not be sent. Please contact us another way."))
    else:
        customer = lfs.customer.utils.get_customer(request)
        product_id = request.GET.get("product_id", None)
        subject = ""
        try:
            name = customer.address.firstname + " " + customer.address.lastname
            email = customer.address.email
        except AttributeError:
            name = ""
            email = ""

        if product_id:
            try:
                product = Product.objects.get(pk=product_id, active=True)
            except (Product.DoesNotExist, ValueError):
                pass
            else:
                sku = product.get_sku()
                if sku:
                    sku = " (%s)" % sku
                subject = _("Availability of '%(product_name)s'%(sku)s") % dict(
                    product_name=product.get_name(), sku=sku
                )

        form = contact_form(initial={"name": name, "email": email, "subject": subject})

    return render(
        request,
        template_name,
        {
            "form": form,
        },
    )


def contact_form_sent(request: HttpRequest, template_name: str = "lfs/contact/contact_form_sent.html") -> HttpResponse:
    """Displays the page after the contact form has been sent."""
    return render(request, template_name, {})
