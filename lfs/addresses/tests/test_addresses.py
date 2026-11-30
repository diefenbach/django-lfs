"""Addresses: how an address is shown, the postal form that follows its country, and the fields an invoice address
needs but a shipping address does not."""

import pytest
from django.contrib.auth.models import AnonymousUser
from django.contrib.sessions.backends.db import SessionStore
from django.core.cache import cache
from django.core.management import call_command
from django.test import RequestFactory

from lfs.addresses.models import Address
from lfs.addresses.utils import AddressManagement
from lfs.core.models import Country
from lfs.customer.models import Customer

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def shop():
    cache.clear()
    call_command("loaddata", "lfs_shop.xml", verbosity=0)


@pytest.fixture
def request_():
    request = RequestFactory().get("/")
    request.user = AnonymousUser()
    request.session = SessionStore()
    return request


def address(country="de", **fields):
    values = {"firstname": "Jane", "lastname": "Doe", "line1": "Hauptstr. 1", "city": "Berlin", "zip_code": "10115"}
    values.update(fields)
    return Address.objects.create(country=Country.objects.get(code=country), **values)


def test_the_values_around_the_postal_part_leave_out_empty_ones():
    jane = address(company_name="", phone="030 123", email="")

    assert [(v["attribute"], v["div"]) for v in jane.get_values_before_postal()] == [
        ("firstname", False),
        ("lastname", False),
    ]
    assert [v["value"] for v in jane.get_values_after_postal()] == ["030 123"]


def test_as_html_shows_the_address(request_):
    html = address(company_name="Doe Ltd.").as_html(request_, "invoice")

    for text in ("Jane", "Doe", "Doe Ltd.", "Hauptstr. 1", "10115", "Berlin"):
        assert text in html


def test_the_postal_form_follows_the_country_and_offers_the_shops_countries(request_):
    customer = Customer.objects.create()
    request = request_

    us = AddressManagement(customer, address("us", state="TX"), "invoice").render(request)
    de = AddressManagement(customer, address("de"), "invoice").render(request)

    assert 'name="invoice-state"' in us and 'name="invoice-state"' not in de
    assert 'value="NL"' not in de
    assert 'value="NL"' in AddressManagement(customer, address("de"), "shipping").render(request)


@pytest.mark.parametrize(
    "missing, valid", [("invoice-phone", False), ("invoice-email", False), ("shipping-phone", True)]
)
def test_an_invoice_address_needs_phone_and_email_a_shipping_address_not(missing, valid):
    customer = Customer.objects.create()
    data = {
        "invoice-firstname": "Jane",
        "invoice-lastname": "Doe",
        "invoice-line1": "Hauptstr. 1",
        "invoice-city": "Berlin",
        "invoice-code": "10115",
        "invoice-country": "DE",
        "invoice-phone": "030 123",
        "invoice-email": "jane@example.com",
        "shipping-firstname": "Jane",
        "shipping-lastname": "Doe",
        "shipping-line1": "Hauptstr. 1",
        "shipping-city": "Berlin",
        "shipping-code": "10115",
        "shipping-country": "DE",
        "shipping-phone": "030 123",
    }
    del data[missing]
    address_type = missing.split("-")[0]

    assert AddressManagement(customer, address(), address_type, data).is_valid() is valid
