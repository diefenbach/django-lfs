"""Login with the e-mail address, which the shop's login form asks for."""

import re

import pytest
from django.contrib.auth.models import User
from django.core.management import call_command
from django.urls import reverse


@pytest.fixture
def shop(db):
    """The default shop."""
    call_command("loaddata", "lfs_shop.xml", verbosity=0)


@pytest.fixture
def customer(db):
    """A customer whose username is not the e-mail address, as for old accounts with truncated usernames."""
    return User.objects.create_user(username="doe", email="Doe@Example.com", password="secret-pw-1")


def login(client, username):
    return client.post(reverse("lfs_login"), {"action": "login", "username": username, "password": "secret-pw-1"})


def test_logout_form_in_the_header_logs_out(client, shop, customer):
    """LFS logs out only by POST; a link (GET) answers 405 and leaves the customer logged in."""
    login(client, "doe@example.com")
    html = client.get(reverse("lfs_shop_view")).content.decode()
    [action] = re.findall(
        r'<form action="([^"]+)" method="post"[^>]*>\s*<input type="hidden" name="csrfmiddlewaretoken"'
        r"[^>]*>\s*<button[^>]*>Logout</button>",
        html,
    )

    client.post(action)

    assert "_auth_user_id" not in client.session
