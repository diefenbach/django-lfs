"""System checks for the former package lfs-contact, which an upgrade with pip leaves installed."""

from collections.abc import Sequence
from typing import Any

from django.apps import AppConfig, apps
from django.core import checks

from lfs.contact.forms import ContactForm
from lfs.core.utils import import_symbol
from lfs.settings import lfs_setting

DEFAULT_FORM = "lfs.contact.forms.ContactForm"


@checks.register()
def check_former_package(app_configs: Sequence[AppConfig] | None = None, **kwargs: Any) -> list[checks.CheckMessage]:
    """Stop startup when ``lfs_contact`` is still in INSTALLED_APPS; LFS has the contact form itself since 1.18."""
    if not apps.is_installed("lfs_contact"):
        return []
    return [
        checks.Error(
            "The package lfs_contact is still in INSTALLED_APPS, but LFS has the contact form itself now.",
            hint="Remove 'lfs_contact' from INSTALLED_APPS and lfs-contact from your requirements.",
            id="lfs.contact.E001",
        )
    ]


@checks.register()
def check_contact_form(app_configs: Sequence[AppConfig] | None = None, **kwargs: Any) -> list[checks.CheckMessage]:
    """Stop startup when ``LFS_CONTACT_FORM`` cannot be imported or is no subclass of LFS's ContactForm.

    Only LFS's form keeps bots out (honeypot and signed start time). The form of lfs-contact 2.0 still imports after
    an upgrade, but has neither, so the contact form would silently lose its protection.
    """
    path = lfs_setting("LFS_CONTACT_FORM")
    try:
        form = import_symbol(path)
    except (ImportError, AttributeError, ValueError) as error:
        problem = f"cannot be imported ({error})"
    else:
        if isinstance(form, type) and issubclass(form, ContactForm):
            return []
        problem = f"is no subclass of {DEFAULT_FORM}, so it has no protection against bots"
    return [
        checks.Error(
            f"LFS_CONTACT_FORM is {path!r}, which {problem}.",
            hint=f"Delete the setting to use LFS's form, or set it to {DEFAULT_FORM} or a subclass of it.",
            id="lfs.contact.E002",
        )
    ]
