"""Sending the contact form's message to the shop."""

import datetime

from django.core.mail import EmailMultiAlternatives
from django.http import HttpRequest
from django.template.loader import render_to_string
from django.utils.translation import gettext as _

import lfs.core.utils
from lfs.contact.forms import PROTECTION_FIELDS, ContactForm


def send_contact_mail(request: HttpRequest, form: ContactForm, template: str = "lfs/mail/contact_mail.html") -> None:
    """Sends an internal mail to the shop's notification addresses after a visitor has sent the contact form.

    The mail comes from the shop's ``from_email``, so that the shop's mail server and the receivers' SPF/DMARC checks
    accept it; the visitor's e-mail address is its ``Reply-To``, so that answering goes to the visitor. Line breaks in
    the subject, which the visitor controls, become spaces, as a mail header cannot contain them.

    The mail lists every field of the form except the subject, a captcha and the fields that keep bots out.
    """
    shop = lfs.core.utils.get_default_shop()
    subject = form.cleaned_data.get("subject", "").strip()
    if not subject:
        subject = _("New message")
    subject = _("[%(shop)s contact form] %(subject)s") % {"shop": shop.name, "subject": subject}
    subject = " ".join(subject.split())
    to = shop.get_notification_emails()

    fields = []
    for field_name, field in form.fields.items():
        if field_name in ["subject", "captcha", *PROTECTION_FIELDS]:
            continue
        fields.append({"label": _(field.label.title()), "value": form.cleaned_data.get(field_name)})

    text = render_to_string(
        template,
        {
            "date": datetime.datetime.now(),
            "shop": shop,
            "fields": fields,
        },
    )

    mail = EmailMultiAlternatives(
        subject=subject, body="", from_email=shop.from_email, to=to, reply_to=[form.cleaned_data["email"]]
    )
    mail.attach_alternative(text, "text/html")

    mail.send()
