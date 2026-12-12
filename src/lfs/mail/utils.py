"""The mails the shop sends to customers and to the shop's notification addresses."""

import logging
from typing import TYPE_CHECKING

from django.contrib.contenttypes.models import ContentType
from django.contrib.sites.models import Site
from django.core.mail import EmailMultiAlternatives
from django.template import TemplateDoesNotExist
from django.template.loader import render_to_string
from django.core.mail import EmailMessage
from django.urls import reverse
from django.utils.translation import gettext
from django.utils.translation import gettext_lazy as _

from lfs.catalog.models import BackInStockSubscription
from lfs.core.templatetags.lfs_seo_tags import variant_name

if TYPE_CHECKING:
    from reviews.models import Review

logger = logging.getLogger(__name__)


def _send(mail: EmailMessage) -> bool:
    """Sends ``mail`` and returns whether it went out; if the mail server fails, the error is logged with its
    traceback instead of being swallowed, and the order, payment or registration that caused the mail goes on."""
    try:
        mail.send()
    except Exception:
        logger.exception("Could not send the mail %r to %s", str(mail.subject), ", ".join(mail.recipients()))
        return False
    return True


def send_order_sent_mail(order):
    """Sends an order has been sent mail to the shop customer"""
    import lfs.core.utils

    shop = lfs.core.utils.get_default_shop()

    try:
        subject = render_to_string("lfs/mail/order_sent_subject.txt", context={"order": order})
    except TemplateDoesNotExist:
        subject = _("Your order has been sent")

    from_email = shop.from_email
    to = [order.customer_email]
    bcc = shop.get_notification_emails()

    # text
    text = render_to_string("lfs/mail/order_sent_mail.txt", context={"order": order})
    mail = EmailMultiAlternatives(subject=subject, body=text, from_email=from_email, to=to, bcc=bcc)

    # html
    html = render_to_string(
        "lfs/mail/order_sent_mail.html",
        context={"order": order},
    )

    mail.attach_alternative(html, "text/html")
    _send(mail)


def send_order_paid_mail(order):
    """Sends an order has been paid mail to the shop customer."""
    import lfs.core.utils

    shop = lfs.core.utils.get_default_shop()

    try:
        subject = render_to_string(
            "lfs/mail/order_paid_subject.txt",
            context={"order": order},
        )
    except TemplateDoesNotExist:
        subject = _("Your order has been paid")

    from_email = shop.from_email
    to = [order.customer_email]
    bcc = shop.get_notification_emails()

    # text
    text = render_to_string(
        "lfs/mail/order_paid_mail.txt",
        context={"order": order},
    )
    mail = EmailMultiAlternatives(subject=subject, body=text, from_email=from_email, to=to, bcc=bcc)

    # html
    html = render_to_string(
        "lfs/mail/order_paid_mail.html",
        context={"order": order},
    )

    mail.attach_alternative(html, "text/html")
    _send(mail)


def send_order_received_mail(request, order):
    """Sends an order received mail to the shop customer.

    Customer information is taken from the provided order.
    """
    import lfs.core.utils

    shop = lfs.core.utils.get_default_shop()

    try:
        subject = render_to_string(
            "lfs/mail/order_received_subject.txt",
            context={"order": order},
        )
    except TemplateDoesNotExist:
        subject = _("Your order has been received")

    from_email = shop.from_email
    to = [order.customer_email]
    bcc = shop.get_notification_emails()

    # text
    text = render_to_string("lfs/mail/order_received_mail.txt", request=request, context={"order": order})
    mail = EmailMultiAlternatives(subject=subject, body=text, from_email=from_email, to=to, bcc=bcc)

    # html
    html = render_to_string(
        "lfs/mail/order_received_mail.html",
        request=request,
        context={"order": order},
    )

    mail.attach_alternative(html, "text/html")
    _send(mail)


def send_customer_added(user):
    """Sends a mail to a newly registered user."""
    import lfs.core.utils

    shop = lfs.core.utils.get_default_shop()

    from_email = shop.from_email
    to = [user.email]
    bcc = shop.get_notification_emails()

    # text
    text = render_to_string(
        "lfs/mail/new_user_mail.txt",
        context={"user": user, "shop": shop},
    )

    # subject
    subject = render_to_string(
        "lfs/mail/new_user_mail_subject.txt",
        context={"user": user, "shop": shop},
    )

    mail = EmailMultiAlternatives(subject=subject, body=text, from_email=from_email, to=to, bcc=bcc)

    # html
    html = render_to_string(
        "lfs/mail/new_user_mail.html",
        {
            "user": user,
            "shop": shop,
        },
    )

    mail.attach_alternative(html, "text/html")
    _send(mail)


def send_review_added(review: "Review") -> None:
    """Sends a mail to the shop's notification addresses that ``review`` has been added.

    If the review still needs approval (it is not active), the mail links its page in the management, where the owner
    activates it; the link only opens the page, so a mail scanner that follows it changes nothing.
    """
    import lfs.core.utils

    shop = lfs.core.utils.get_default_shop()

    subject = _("New review has been added")
    from_email = shop.from_email
    to = shop.get_notification_emails()

    ctype = ContentType.objects.get_for_id(review.content_type_id)
    product = ctype.get_object_for_this_type(pk=review.content_id)
    site = f"https://{Site.objects.get_current().domain}"
    context = {
        "site": site,
        "review": review,
        "product": product,
        "manage_url": site + reverse("lfs_manage_review", args=[review.id]),
    }

    text = render_to_string("lfs/mail/review_added_mail.txt", context=context)
    mail = EmailMultiAlternatives(subject=subject, body=text, from_email=from_email, to=to)

    html = render_to_string("lfs/mail/review_added_mail.html", context)

    mail.attach_alternative(html, "text/html")
    _send(mail)


def send_review_thanks(review: "Review") -> None:
    """Sends a thank-you mail to the author of ``review``, if the review has an e-mail address.

    If the review is not active yet, the mail says that it appears after a check.
    """
    import lfs.core.utils

    if not review.email:
        return

    shop = lfs.core.utils.get_default_shop()

    ctype = ContentType.objects.get_for_id(review.content_type_id)
    product = ctype.get_object_for_this_type(pk=review.content_id)

    subject = _("Thank you for your review of %(product)s") % {"product": product.get_name()}
    context = {
        "site": f"https://{Site.objects.get_current().domain}",
        "shop": shop,
        "review": review,
        "product": product,
    }

    text = render_to_string("lfs/mail/review_thanks_mail.txt", context=context)
    mail = EmailMultiAlternatives(subject=subject, body=text, from_email=shop.from_email, to=[review.email])

    html = render_to_string("lfs/mail/review_thanks_mail.html", context)
    mail.attach_alternative(html, "text/html")
    _send(mail)


def _send_back_in_stock(subscription: BackInStockSubscription, subject: str, template: str, base_url: str) -> bool:
    """Renders ``lfs/mail/<template>.txt`` and ``.html`` for ``subscription``, sends them from the shop's address to
    the subscribed address and returns whether the mail went out. Links start with ``base_url``."""
    import lfs.core.utils

    shop = lfs.core.utils.get_default_shop()
    product = subscription.product
    context = {
        "shop": shop,
        "product": product,
        "product_name": variant_name(product),
        "product_url": base_url + product.get_absolute_url(),
        "confirm_url": base_url + reverse("lfs_back_in_stock_confirm", args=[subscription.token]),
        "unsubscribe_url": base_url + reverse("lfs_back_in_stock_unsubscribe", args=[subscription.token]),
    }
    text = render_to_string(f"lfs/mail/{template}.txt", context)
    mail = EmailMultiAlternatives(subject=subject, body=text, from_email=shop.from_email, to=[subscription.email])
    mail.attach_alternative(render_to_string(f"lfs/mail/{template}.html", context), "text/html")
    return _send(mail)


def send_back_in_stock_confirmation_mail(subscription: BackInStockSubscription, base_url: str) -> bool:
    """Asks the customer to confirm the back-in-stock notification through its link (double opt-in). ``base_url``
    is the shop's address of the current request, e.g. ``https://shop.example.com``."""
    subject = gettext("Please confirm: notification for %(product)s") % {"product": variant_name(subscription.product)}
    return _send_back_in_stock(subscription, subject, "back_in_stock_confirm_mail", base_url)


def send_back_in_stock_already_subscribed_mail(subscription: BackInStockSubscription, base_url: str) -> bool:
    """Tells the owner of a confirmed address that subscribed again that it is on the list already, with the link to
    cancel. The shop's answer is the same as for a new address, so only the owner learns this. ``base_url`` is the
    shop's address of the current request."""
    subject = gettext("You are already on the list for %(product)s") % {"product": variant_name(subscription.product)}
    return _send_back_in_stock(subscription, subject, "back_in_stock_already_subscribed_mail", base_url)


def send_back_in_stock_mail(subscription: BackInStockSubscription) -> bool:
    """Tells the customer that the product is deliverable again; returns whether the mail went out. Sent without a
    request, so the links start with the current ``Site``'s domain and https."""
    subject = gettext("%(product)s is deliverable again") % {"product": variant_name(subscription.product)}
    return _send_back_in_stock(
        subscription, subject, "back_in_stock_mail", f"https://{Site.objects.get_current().domain}"
    )
