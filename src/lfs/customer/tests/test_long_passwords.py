"""Customers can use long passwords, as password managers generate them: registration on the login page and in the
checkout accepts them, and the customer logs in with them afterwards."""

import time

import pytest
from django.contrib.auth.models import User
from django.urls import reverse

from lfs.customer.forms import sign_form_start

LONG_PASSWORD = "Xy7#" * 16  # 64 characters


@pytest.mark.django_db
@pytest.mark.parametrize("url_name", ["lfs_login", "lfs_checkout_login"])
def test_a_customer_registers_with_a_long_password_and_logs_in_with_it(client, shop, url_name: str):
    client.post(
        reverse(url_name),
        {
            "action": "register",
            "email": "new@example.com",
            "password_1": LONG_PASSWORD,
            "password_2": LONG_PASSWORD,
            "started": sign_form_start(time.time() - 10),
        },
    )
    assert User.objects.filter(email="new@example.com").exists()
    client.logout()

    client.post(reverse("lfs_login"), {"action": "login", "username": "new@example.com", "password": LONG_PASSWORD})

    assert client.session.get("_auth_user_id") == str(User.objects.get(email="new@example.com").pk)
