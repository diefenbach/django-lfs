"""Registration on the login page and in the checkout checks the password with the validators of
``AUTH_PASSWORD_VALIDATORS``, as Django's own password forms do."""

import time

import pytest
from django.contrib.auth.models import User
from django.urls import reverse

from lfs.customer.forms import sign_form_start

VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 12},
    },
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
]


def register(client, url_name: str, password: str, email: str = "new@example.com"):
    """Send the registration form of ``url_name`` with ``password`` in both password fields."""
    return client.post(
        reverse(url_name),
        {
            "action": "register",
            "email": email,
            "password_1": password,
            "password_2": password,
            "started": sign_form_start(time.time() - 10),
        },
    )


@pytest.fixture
def validators(settings):
    settings.AUTH_PASSWORD_VALIDATORS = VALIDATORS


@pytest.mark.django_db
@pytest.mark.parametrize("url_name", ["lfs_login", "lfs_checkout_login"])
@pytest.mark.parametrize(
    ("password", "message"),
    [
        ("Xy7#short", "This password is too short. It must contain at least 12 characters."),
        ("playstation2", "This password is too common."),
        ("new@example.com", "The password is too similar to the email address."),
    ],
    ids=["too short", "too common", "like the e-mail"],
)
def test_a_password_the_validators_refuse_is_rejected(client, shop, validators, url_name, password, message):
    response = register(client, url_name, password)

    assert response.status_code == 200
    assert message in response.content.decode()
    assert not User.objects.filter(email="new@example.com").exists()


@pytest.mark.django_db
@pytest.mark.parametrize("url_name", ["lfs_login", "lfs_checkout_login"])
def test_a_password_the_validators_accept_registers(client, shop, validators, url_name):
    register(client, url_name, "Xy7#Kq9!Lm2$Vb")

    assert User.objects.filter(email="new@example.com").exists()
