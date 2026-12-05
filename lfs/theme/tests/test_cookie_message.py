"""Messages that LFS puts into the cookie ``message`` before a redirect (logged in, logged out, registered, ...) show
once on whatever page the redirect leads to, escaped."""

import re
import time

import pytest
from django.contrib.auth.models import User
from django.urls import reverse

from lfs.core.utils import lfs_quote
from lfs.customer.forms import sign_form_start


def notices(response) -> list[str]:
    """The texts of the cookie message alerts on the page of ``response``, without their close buttons."""
    return re.findall(r'<div class="cookie-message[^"]*"[^>]*>\s*(.*?)\s*<button', response.content.decode(), re.S)


@pytest.fixture
def user(shop) -> User:
    """A registered customer."""
    return User.objects.create_user("jane@example.com", "jane@example.com", "Secret-pass-42")


def test_the_page_after_the_login_says_so_once(client, user):
    response = client.post(
        reverse("lfs_login"),
        {"action": "login", "username": "jane@example.com", "password": "Secret-pass-42", "next": "/"},
        follow=True,
    )

    assert notices(response) == ["You have been logged in."]


def test_the_page_after_the_logout_says_so_once(client, user):
    client.force_login(user)

    response = client.post(reverse("lfs_logout"), follow=True)

    assert notices(response) == ["You have been logged out."]


def test_the_page_after_the_registration_says_so_once(client, shop):
    response = client.post(
        reverse("lfs_login"),
        {
            "action": "register",
            "email": "new@example.com",
            "password_1": "secret",
            "password_2": "secret",
            "started": sign_form_start(time.time() - 10),
            "next": "/",
        },
        follow=True,
    )

    assert notices(response) == ["You have been registered and logged in."]


def test_a_page_without_a_message_shows_no_notice(client, shop):
    assert notices(client.get("/")) == []


def test_the_message_is_escaped(client, shop):
    """The cookie comes from the browser, so anyone can put markup into it."""
    client.cookies["message"] = lfs_quote('<script>alert("x")</script>')

    response = client.get("/")

    assert notices(response) == ["&lt;script&gt;alert(&quot;x&quot;)&lt;/script&gt;"]
    assert '<script>alert("x")</script>' not in response.content.decode()
