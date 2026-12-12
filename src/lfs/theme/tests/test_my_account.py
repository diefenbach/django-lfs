"""My account: the navigation marks the current page, orders show their state, the order leaves out what it lacks,
and the overview shows the latest orders."""

import re

import pytest
from django.contrib.auth.models import User
from django.core.management import call_command
from django.urls import reverse

from lfs.addresses.models import Address
from lfs.core.models import Country
from lfs.order.models import Order
from lfs.order.settings import CANCELED, PAID, SUBMITTED


@pytest.fixture
def customer(db, client) -> User:
    """A logged-in customer with four orders: two paid, one submitted, the newest one canceled."""
    call_command("loaddata", "lfs_shop.xml", verbosity=0)
    user = User.objects.create_user("max", "max@example.com", "secret")
    country, _ = Country.objects.get_or_create(code="de", defaults={"name": "Germany"})
    address = Address.objects.create(
        firstname="Max", lastname="Muster", line1="Main street 1", zip_code="12345", city="Town", country=country
    )
    for number, state in (("1001", PAID), ("1002", PAID), ("1003", SUBMITTED), ("1004", CANCELED)):
        Order.objects.create(
            user=user,
            number=number,
            state=state,
            price=10,
            invoice_address=address,
            shipping_address=address,
            customer_email="max@example.com",
        )
    client.force_login(user)
    return user


def page(client, url: str) -> str:
    """The page at ``url`` as text."""
    response = client.get(url)
    assert response.status_code == 200
    return response.content.decode()


@pytest.mark.parametrize(
    "url_name, link",
    [("lfs_my_account", "lfs_my_account"), ("lfs_my_orders", "lfs_my_orders"), ("lfs_my_email", "lfs_my_email")],
)
def test_navigation_marks_the_current_page(client, customer, url_name, link):
    """Without the mark the customer could not tell from the navigation where they are."""
    html = page(client, reverse(url_name))

    current = re.findall(r'<a href="([^"]+)" class="account-nav-link active" aria-current="page">', html)
    assert current == [reverse(link)]


def test_order_page_marks_orders_as_current(client, customer):
    order = Order.objects.get(number="1001")

    html = page(client, reverse("lfs_my_order", args=[order.id]))

    assert re.findall(r'<a href="([^"]+)" class="account-nav-link active"', html) == [reverse("lfs_my_orders")]


def test_orders_show_their_state_as_a_badge(client, customer):
    """The badge's colour comes from the state class: green when paid, red when canceled."""
    html = page(client, reverse("lfs_my_orders"))

    states = re.findall(
        r'<span class="order-number">(\d+)</span>.*?<span class="order-state order-state-(\d+)">', html, re.S
    )
    assert states == [("1004", str(CANCELED)), ("1003", str(SUBMITTED)), ("1002", str(PAID)), ("1001", str(PAID))]


def test_order_without_shipping_and_payment_method_does_not_show_none(client, customer):
    """The order showed "None" for a missing shipping or payment method."""
    order = Order.objects.get(number="1001")

    html = page(client, reverse("lfs_my_order", args=[order.id]))

    assert "None" not in html
    assert "Shipping method" not in html and "Payment method" not in html


def test_overview_shows_the_three_latest_orders(client, customer):
    html = page(client, reverse("lfs_my_account"))

    assert re.findall(r'<span class="order-number">(\d+)</span>', html) == ["1004", "1003", "1002"]
