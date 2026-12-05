"""The shop's notices (logged in, logged out, registered, a product that could not be added, ...) come from Django's
messages framework and show once, escaped and coloured by their level, on whatever page comes next."""

import re
import time

import pytest
from django.contrib.auth.models import User
from django.urls import reverse

from lfs.customer.forms import sign_form_start


def notices(response) -> list[tuple[str, str]]:
    """The level classes and texts of the message alerts on the page of ``response``, without their close buttons."""
    return re.findall(
        r'<div class="shop-message alert alert-(\w+)[^"]*"[^>]*>\s*(.*?)\s*<button', response.content.decode(), re.S
    )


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

    assert notices(response) == [("success", "You have been logged in.")]
    assert notices(client.get("/")) == []


def test_the_page_after_the_logout_says_so_once(client, user):
    client.force_login(user)

    response = client.post(reverse("lfs_logout"), follow=True)

    assert notices(response) == [("success", "You have been logged out.")]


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

    assert notices(response) == [("success", "You have been registered and logged in.")]


def test_a_page_without_a_message_shows_no_notice(client, shop):
    assert notices(client.get("/")) == []


def test_a_forged_message_cookie_shows_nothing(client, shop):
    """The old cookie ``message`` came from the browser, so anyone could put a text of their choice on the page."""
    client.cookies["message"] = "You%20have%20won"

    assert "You have won" not in client.get("/").content.decode()
