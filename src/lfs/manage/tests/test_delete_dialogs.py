"""The confirmation dialogs before a deletion show the real data of what is about to be deleted, in the shop's
language and with units, and they open in the modal whose title they fill."""

import re
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
from django.urls import reverse

from lfs.cart.models import Cart, CartItem
from lfs.catalog.models import DeliveryTime, Product, Property
from lfs.catalog.settings import DELIVERY_TIME_UNIT_WEEKS, PROPERTY_SELECT_FIELD
from lfs.discounts.models import Discount
from lfs.discounts.settings import DISCOUNT_TYPE_ABSOLUTE, DISCOUNT_TYPE_PERCENTAGE


def details(html: str) -> dict[str, str]:
    """Return the label/value pairs of a dialog's details list, labels without colon, whitespace collapsed."""

    def text(fragment: str) -> str:
        return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", fragment)).strip()

    pairs = re.findall(r"<dt[^>]*>(.*?)</dt>\s*<dd[^>]*>(.*?)</dd>", html, re.S)
    return {text(label).rstrip(":"): text(value) for label, value in pairs}


def test_order_dialog_shows_the_customers_name_and_the_total_with_currency(authenticated_client, order):
    response = authenticated_client.get(reverse("lfs_manage_delete_order_confirm", args=[order.id]))

    shown = details(response.content.decode())
    assert shown["Customer"] == "John Doe"
    assert shown["Total"] == "99.99 EUR"


@pytest.mark.django_db
def test_cart_dialog_shows_item_count_total_and_local_creation_date(authenticated_client, settings):
    settings.LANGUAGE_CODE = "de"
    cart = Cart.objects.create(session="session")
    Cart.objects.filter(pk=cart.pk).update(creation_date=datetime(2026, 3, 1, 13, 5, tzinfo=ZoneInfo("Europe/Berlin")))
    lamp = Product.objects.create(name="Lamp", slug="lamp", price=20, active=True)
    chair = Product.objects.create(name="Chair", slug="chair", price=5, active=True)
    CartItem.objects.create(cart=cart, product=lamp, amount=2)
    CartItem.objects.create(cart=cart, product=chair, amount=1)

    response = authenticated_client.get(reverse("lfs_manage_delete_cart_confirm", args=[cart.id]))

    shown = details(response.content.decode())
    assert shown["Artikel"] == "3"
    assert shown["Summe"] == "45,00 EUR"
    assert shown["Erstellt am"] == "01.03.2026 13:05"


@pytest.mark.django_db
def test_property_dialog_shows_the_type_label(authenticated_client):
    colour = Property.objects.create(name="Colour", title="Colour", type=PROPERTY_SELECT_FIELD)

    response = authenticated_client.get(reverse("lfs_delete_property_confirm", args=[colour.id]))

    assert details(response.content.decode())["Type"] == "Select field"


def test_action_dialog_shows_the_group(authenticated_client, action):
    response = authenticated_client.get(reverse("lfs_manage_delete_action_confirm", args=[action.pk]))

    assert details(response.content.decode())["Group"] == action.group.name


@pytest.mark.django_db
def test_delivery_time_dialog_shows_min_and_max_with_their_unit(authenticated_client):
    weeks = DeliveryTime.objects.create(min=1, max=2, unit=DELIVERY_TIME_UNIT_WEEKS)

    response = authenticated_client.get(reverse("lfs_manage_delete_delivery_time_confirm", args=[weeks.pk]))

    shown = details(response.content.decode())
    assert (shown["Min"], shown["Max"], shown["Unit"]) == ("1", "2", "weeks")
    assert "Min Days" not in shown


@pytest.mark.django_db
@pytest.mark.parametrize(
    "discount_type, value, expected",
    [(DISCOUNT_TYPE_PERCENTAGE, 2, "2,00 %"), (DISCOUNT_TYPE_ABSOLUTE, 5, "5,00 EUR")],
)
def test_discount_dialog_shows_the_value_with_its_unit(authenticated_client, settings, discount_type, value, expected):
    settings.LANGUAGE_CODE = "de"
    discount = Discount.objects.create(name="Spring", value=value, type=discount_type)

    response = authenticated_client.get(reverse("lfs_manage_delete_discount_confirm", args=[discount.id]))

    assert details(response.content.decode())["Wert"] == expected


@pytest.mark.parametrize(
    "page, page_id, confirm",
    [
        ("lfs_manage_action", "action", "lfs_manage_delete_action_confirm"),
        ("lfs_manage_delivery_time", "delivery_time", "lfs_manage_delete_delivery_time_confirm"),
    ],
)
def test_delete_dialog_opens_in_the_modal_whose_title_it_fills(authenticated_client, request, page, page_id, confirm):
    """The dialog sends its title out of band to one modal; loaded into another, the dialog has no title."""
    obj = request.getfixturevalue(page_id)
    confirm_url = reverse(confirm, args=[obj.pk])

    page_html = authenticated_client.get(reverse(page, args=[obj.pk])).content.decode()
    button = re.search(r'hx-get="%s"\s+hx-target="#([\w-]+)"' % re.escape(confirm_url), page_html)
    dialog = authenticated_client.get(confirm_url).content.decode()
    title = re.search(r'id="([\w-]+)"[^>]*hx-swap-oob', dialog)

    assert button.group(1).replace("modal-body", "") == title.group(1).replace("modal-title", "")
