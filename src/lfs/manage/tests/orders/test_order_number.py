"""The management shows an order by its order number, the number the customer knows, on every page where a manager
sees an order: the order list, the order's page (sidebar and breadcrumb), the delete and resend dialogs, the
dashboard, the rating mails and the customer's page. The internal ID only appears in URLs, and in place of the number
for an old order that has none."""

import re
from collections.abc import Callable

import pytest
from django.contrib.auth.models import User
from django.urls import reverse
from django.utils import timezone

from lfs.addresses.models import Address
from lfs.customer.models import Customer
from lfs.order.models import Order
from lfs.order.settings import CLOSED

pytestmark = pytest.mark.django_db

# Each page that shows the order, by the URL of the page for the order.
PAGES: dict[str, Callable[[Order], str]] = {
    "order list": lambda o: reverse("lfs_manage_orders"),
    "order page": lambda o: reverse("lfs_manage_order", kwargs={"order_id": o.id}),
    "delete dialog": lambda o: reverse("lfs_manage_delete_order_confirm", kwargs={"order_id": o.id}),
    "resend dialog": lambda o: reverse("lfs_manage_send_order_confirm", kwargs={"order_id": o.id}),
    "dashboard": lambda o: reverse("lfs_manage_dashboard"),
    "rating mails": lambda o: reverse("lfs_manage_rating_mails"),
    "customer page": lambda o: reverse("lfs_manage_customer", kwargs={"customer_id": Customer.objects.get().id}),
}


def closed_order(pk: int, number: str) -> Order:
    """A closed order of a registered customer, due for a rating mail, with the given ID and number."""
    user = User.objects.create_user("jane", email="jane@example.com")
    Customer.objects.create(user=user)
    address = Address.objects.create(firstname="Jane", lastname="Doe")
    order = Order.objects.create(
        id=pk,
        number=number,
        user=user,
        state=CLOSED,
        invoice_address=address,
        shipping_address=address,
        customer_firstname="Jane",
        customer_lastname="Doe",
        customer_email="jane@example.com",
    )
    Order.objects.filter(pk=order.pk).update(state_modified=timezone.now() - timezone.timedelta(days=20))
    return order


def words(html: str) -> list[str]:
    """Return the words a manager reads on the page: the text without tags, attributes and URLs."""
    return re.sub(r"<[^>]*>", " ", html).split()


@pytest.mark.parametrize("page", PAGES)
def test_a_page_shows_the_order_by_its_number(manager, page: str):
    order = closed_order(pk=31337, number="20824")

    shown = words(manager.get(PAGES[page](order)).content.decode())

    assert "20824" in shown
    assert not [word for word in shown if "31337" in word]


@pytest.mark.parametrize("page", PAGES)
def test_a_page_shows_an_order_without_number_by_its_id_without_hash(manager, page: str):
    """Orders from before order numbers existed have none; they are shown by their ID, in the same way everywhere."""
    order = closed_order(pk=31337, number="")

    shown = words(manager.get(PAGES[page](order)).content.decode())

    assert "31337" in shown
    assert "#31337" not in shown


def test_the_order_list_names_the_column_order_number_in_german(manager, settings):
    settings.LANGUAGE_CODE = "de"
    closed_order(pk=31337, number="20824")

    html = manager.get(reverse("lfs_manage_orders")).content.decode()

    headers = [" ".join(words(th)) for th in re.findall(r"<th[^>]*>(.*?)</th>", html, re.S)]
    assert headers[0] == "Bestellnummer"


def test_the_result_of_sending_rating_mails_shows_the_orders_by_their_number(manager):
    closed_order(pk=31337, number="20824")

    shown = words(
        manager.post(reverse("lfs_send_rating_mails"), {"test": "1"}, headers={"HX-Request": "true"}).content.decode()
    )

    assert "20824" in shown
    assert "31337" not in shown
