"""System checks of the contact form: the former package lfs-contact, left installed by an upgrade with pip, must stop
startup instead of running the contact form without its protection against bots."""

import sys
from pathlib import Path

import pytest
from django import forms
from django.conf import settings
from django.core import checks
from django.core.management import call_command
from django.core.management.base import SystemCheckError
from django.test import override_settings

from lfs.contact.forms import ContactForm


class PhoneContactForm(ContactForm):
    phone = forms.CharField()


@pytest.fixture
def former_package(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> str:
    """Write an importable ``lfs_contact`` like lfs-contact 2.0: an app whose ContactForm has no honeypot and no start
    time. Return its name for INSTALLED_APPS."""
    package = tmp_path / "lfs_contact"
    package.mkdir()
    (package / "__init__.py").write_text("")
    (package / "forms.py").write_text(
        "from django import forms\n\n\nclass ContactForm(forms.Form):\n    message = forms.CharField()\n"
    )
    monkeypatch.syspath_prepend(str(tmp_path))
    for module in ("lfs_contact", "lfs_contact.forms"):
        monkeypatch.delitem(sys.modules, module, raising=False)
    return "lfs_contact"


def _messages(prefix: str = "lfs.contact.") -> list[checks.CheckMessage]:
    return [message for message in checks.run_checks() if message.id and message.id.startswith(prefix)]


def test_former_package_still_in_installed_apps_stops_startup(former_package: str) -> None:
    with override_settings(INSTALLED_APPS=[*settings.INSTALLED_APPS, former_package]):
        messages = _messages()
        with pytest.raises(SystemCheckError) as error:
            call_command("check")

    assert [(m.id, m.level) for m in messages] == [("lfs.contact.E001", checks.ERROR)]
    assert "lfs_contact" in messages[0].msg
    assert "lfs.contact.E001" in str(error.value)


def test_a_form_of_the_former_package_stops_startup(former_package: str, settings) -> None:
    """lfs-contact 2.0's form still imports after the upgrade, but it has no protection against bots."""
    settings.LFS_CONTACT_FORM = "lfs_contact.forms.ContactForm"

    messages = _messages()
    with pytest.raises(SystemCheckError) as error:
        call_command("check")

    assert [(m.id, m.level) for m in messages] == [("lfs.contact.E002", checks.ERROR)]
    assert "LFS_CONTACT_FORM" in messages[0].msg and "lfs_contact.forms.ContactForm" in messages[0].msg
    assert "lfs.contact.forms.ContactForm" in messages[0].hint
    assert "lfs.contact.E002" in str(error.value)


def test_a_form_that_cannot_be_imported_stops_startup(settings) -> None:
    settings.LFS_CONTACT_FORM = "myshop.forms.ContactFrom"

    messages = _messages()

    assert [m.id for m in messages] == ["lfs.contact.E002"]
    assert "myshop.forms.ContactFrom" in messages[0].msg


def test_the_default_form_and_a_subclass_of_it_pass(settings) -> None:
    assert _messages() == []

    settings.LFS_CONTACT_FORM = f"{__name__}.PhoneContactForm"

    assert _messages() == []
