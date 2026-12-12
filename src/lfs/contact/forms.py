"""The contact form of LFS, which keeps bots out without a captcha."""

import logging
import time
from typing import Any, NoReturn

from django import forms
from django.core import signing
from django.forms import HiddenInput
from django.utils.translation import gettext_lazy as _

logger = logging.getLogger(__name__)

# A person needs at least this long to fill in the contact form; bots are faster.
MIN_SECONDS = 3
# A form sent back later than this is refused, so that a bot cannot replay a start time it fetched once; a person who
# left the page open that long is asked to try again. The registration form (lfs.customer.forms) uses it too.
MAX_SECONDS = 24 * 60 * 60
# The honeypot field, hidden from people; whoever fills it in is a bot.
HONEYPOT_FIELD = "lfs-check"
# The hidden field with the signed time the form was shown.
START_FIELD = "started"
# Fields that only keep bots out; they are not part of the message.
PROTECTION_FIELDS = (HONEYPOT_FIELD, START_FIELD)
# Kept from the former package lfs-contact, so that forms shown before an upgrade can still be sent.
_FORM_START_SALT = "lfs_contact.contact-form-start"


def sign_form_start(timestamp: float) -> str:
    """Return ``timestamp`` (seconds since the epoch) signed, to be sent with the contact form."""
    return signing.dumps(timestamp, salt=_FORM_START_SALT)


class ContactForm(forms.Form):
    """Simple contact form for LFS.

    Instead of a captcha it keeps bots out with a honeypot field ``lfs-check``, which is hidden from people and stays
    empty, and a signed start time ``started``: a form sent back sooner than ``MIN_SECONDS`` after it was shown, or
    later than ``MAX_SECONDS``, or without a valid start time, is refused. Both fields are added in ``__init__`` and checked in ``clean``, so a
    subclass that adds its own fields is protected too, as long as its ``clean`` calls ``super().clean()``.
    """

    name = forms.CharField(label=_("Name"))
    email = forms.EmailField(label=_("E-Mail"))
    subject = forms.CharField(label=_("Subject"), widget=HiddenInput, required=False)
    message = forms.CharField(label=_("Message"), widget=forms.Textarea())

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        # The honeypot. Its name means nothing to browser autofill, so it stays empty like a person leaves it; a
        # hyphenated name cannot be declared as a class attribute, hence here.
        self.fields[HONEYPOT_FIELD] = forms.CharField(
            label="",
            required=False,
            widget=forms.TextInput(
                attrs={
                    "autocomplete": "off",
                    "tabindex": "-1",
                    "aria-hidden": "true",
                    "style": "position:absolute;left:-10000px;width:1px;height:1px;overflow:hidden",
                }
            ),
        )
        self.fields[START_FIELD] = forms.CharField(widget=forms.HiddenInput(), required=False)
        if not self.is_bound:
            # Set also when the view passes its own ``initial`` (name, e-mail, subject).
            self.initial[START_FIELD] = sign_form_start(time.time())

    def clean(self) -> dict[str, Any]:
        """Refuses messages of bots: honeypot filled, start time missing, forged, too recent or expired.

        Every refusal is logged with its reason (without the visitor's data), so that people refused by mistake
        show up in the logs.
        """
        cleaned_data = super().clean()
        if cleaned_data.get(HONEYPOT_FIELD):
            self._refuse("honeypot filled")
        try:
            started = signing.loads(cleaned_data.get(START_FIELD) or "", salt=_FORM_START_SALT, max_age=MAX_SECONDS)
        except signing.SignatureExpired:
            self._refuse("start time expired")
        except signing.BadSignature:
            self._refuse("start time missing or forged")
        seconds = time.time() - float(started)
        if seconds < MIN_SECONDS:
            self._refuse(f"sent {seconds:.1f} s after the form was shown")
        return cleaned_data

    def _refuse(self, reason: str) -> NoReturn:
        """Logs why the message is refused and raises the error the visitor sees."""
        logger.warning("Contact form refused as a bot (%s)", reason)
        raise forms.ValidationError(_("Your message could not be sent. Please try again."))
