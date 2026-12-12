"""A shop replaces the registration form with the setting LFS_REGISTER_FORM; the login page and the checkout both
register with it."""

import time

import pytest
from django import forms
from django.contrib.auth.models import User
from django.urls import reverse

from lfs.customer.forms import RegisterForm, sign_form_start

pytestmark = pytest.mark.django_db


class TermsRegisterForm(RegisterForm):
    """A shop's registration form that also asks to accept the terms."""

    terms = forms.BooleanField(required=True)


@pytest.mark.parametrize("url_name", ["lfs_login", "lfs_checkout_login"])
def test_registration_uses_the_shops_own_form(client, shop, settings, url_name: str):
    settings.LFS_REGISTER_FORM = f"{__name__}.TermsRegisterForm"
    data = {
        "action": "register",
        "email": "new@example.com",
        "password_1": "secret",
        "password_2": "secret",
        "started": sign_form_start(time.time() - 10),
    }

    refused = client.post(reverse(url_name), data)
    assert not User.objects.filter(email="new@example.com").exists()
    assert "terms" in refused.context["register_form"].errors

    client.post(reverse(url_name), data | {"terms": "on"})
    assert User.objects.filter(email="new@example.com").exists()
