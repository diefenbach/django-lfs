"""The confirmation dialogs before a deletion show the real data of what is about to be deleted, in the shop's
language and with units, and they open in the modal whose title they fill."""

import re
from collections.abc import Callable
from datetime import datetime
from html.parser import HTMLParser
from zoneinfo import ZoneInfo

import pytest
from django.urls import reverse

from lfs.cart.models import Cart, CartItem
from lfs.catalog.models import DeliveryTime, Image, Product, Property
from lfs.catalog.settings import DELIVERY_TIME_UNIT_WEEKS, PROPERTY_SELECT_FIELD
from lfs.discounts.models import Discount
from lfs.discounts.settings import DISCOUNT_TYPE_ABSOLUTE, DISCOUNT_TYPE_PERCENTAGE
from lfs.manage.tests.test_delete_views import OBJECTS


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
    [
        (DISCOUNT_TYPE_PERCENTAGE, 2, "2 %"),
        (DISCOUNT_TYPE_PERCENTAGE, 7.5, "7,50 %"),
        (DISCOUNT_TYPE_ABSOLUTE, 5, "5,00 EUR"),
    ],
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


class _Dialog(HTMLParser):
    """Collects what a delete dialog is made of: its title, buttons, forms, detail labels and text."""

    def __init__(self) -> None:
        super().__init__()
        self.title = ""
        self.buttons: list[dict[str, str]] = []
        self.forms: dict[str, dict[str, str]] = {}
        self.labels: list[str] = []
        self.text: list[str] = []
        self._open: tuple[str, dict[str, str]] | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = {name: value or "" for name, value in attrs}
        if tag == "form":
            self.forms[attributes.get("id", "")] = attributes
        if tag in ("h5", "button", "dt") and self._open is None:
            self._open = (tag, attributes | {"text": ""})

    def handle_endtag(self, tag: str) -> None:
        if self._open and self._open[0] == tag:
            name, element = self._open
            element["text"] = " ".join(element["text"].split())
            if name == "h5" and element.get("id") == "modal-title-lg":
                self.title = element["text"]
            elif name == "button":
                self.buttons.append(element)
            elif name == "dt":
                self.labels.append(element["text"])
            self._open = None

    def handle_data(self, data: str) -> None:
        self.text.append(data)
        if self._open:
            self._open[1]["text"] += data


def _image(request: pytest.FixtureRequest) -> tuple[dict[str, str], dict[str, list[str]]]:
    """Select an image of the library: the dialog only shows the posted ids."""
    image = Image.objects.create(title="Logo")
    return {}, {"images": [str(image.pk)]}


def _vouchers(request: pytest.FixtureRequest) -> tuple[dict[str, str], dict[str, list[str]]]:
    """Select a voucher of a group."""
    voucher = request.getfixturevalue("voucher")
    return {"id": voucher.group.pk}, {"voucher-ids": [str(voucher.pk)]}


def _object(delete_name: str, kwarg: str) -> Callable[[pytest.FixtureRequest], tuple[dict, dict]]:
    """Use the object test_delete_views creates for ``delete_name``, addressed by ``kwarg``."""
    return lambda request: ({kwarg: OBJECTS[delete_name](request).pk}, {})


# Every delete dialog of the management: its URL, the URL its form posts to, and what it needs.
DELETE_DIALOGS = {
    "action": (
        "lfs_manage_delete_action_confirm",
        "lfs_manage_delete_action",
        _object("lfs_manage_delete_action", "pk"),
    ),
    "back in stock": (
        "lfs_manage_delete_back_in_stock_confirm",
        "lfs_manage_delete_back_in_stock",
        _object("lfs_manage_delete_back_in_stock", "pk"),
    ),
    "cart": ("lfs_manage_delete_cart_confirm", "lfs_manage_delete_cart", _object("lfs_manage_delete_cart", "id")),
    "category": (
        "lfs_manage_delete_category_confirm",
        "lfs_manage_delete_category",
        _object("lfs_manage_delete_category", "id"),
    ),
    "customer tax": (
        "lfs_manage_delete_customer_tax_confirm",
        "lfs_manage_delete_customer_tax",
        _object("lfs_manage_delete_customer_tax", "id"),
    ),
    "delivery time": (
        "lfs_manage_delete_delivery_time_confirm",
        "lfs_manage_delete_delivery_time",
        _object("lfs_manage_delete_delivery_time", "pk"),
    ),
    "discount": (
        "lfs_manage_delete_discount_confirm",
        "lfs_manage_delete_discount",
        _object("lfs_manage_delete_discount", "id"),
    ),
    "images": ("lfs_manage_images_delete_confirm", "lfs_manage_images_delete", _image),
    "manufacturer": (
        "lfs_delete_manufacturer_confirm",
        "lfs_delete_manufacturer",
        _object("lfs_delete_manufacturer", "id"),
    ),
    "order": (
        "lfs_manage_delete_order_confirm",
        "lfs_manage_delete_order",
        _object("lfs_manage_delete_order", "order_id"),
    ),
    "page": ("lfs_delete_page_confirm", "lfs_delete_page", _object("lfs_delete_page", "id")),
    "payment method": (
        "lfs_manage_delete_payment_method_confirm",
        "lfs_manage_delete_payment_method",
        _object("lfs_manage_delete_payment_method", "id"),
    ),
    "product": (
        "lfs_manage_delete_product_confirm",
        "lfs_manage_delete_product",
        _object("lfs_manage_delete_product", "id"),
    ),
    "product tax": ("lfs_manage_delete_tax_confirm", "lfs_delete_tax", _object("lfs_delete_tax", "pk")),
    "property": ("lfs_delete_property_confirm", "lfs_delete_property", _object("lfs_delete_property", "id")),
    "property group": (
        "lfs_delete_property_group_confirm",
        "lfs_delete_property_group",
        _object("lfs_delete_property_group", "id"),
    ),
    "review": ("lfs_manage_delete_review_confirm", "lfs_delete_review", _object("lfs_delete_review", "id")),
    "shipping method": (
        "lfs_manage_delete_shipping_method_confirm",
        "lfs_manage_delete_shipping_method",
        _object("lfs_manage_delete_shipping_method", "id"),
    ),
    "static block": (
        "lfs_manage_delete_static_block_confirm",
        "lfs_delete_static_block",
        _object("lfs_delete_static_block", "id"),
    ),
    "voucher group": (
        "lfs_manage_delete_voucher_group_confirm",
        "lfs_delete_voucher_group",
        _object("lfs_delete_voucher_group", "id"),
    ),
    "vouchers": ("lfs_manage_delete_vouchers_confirm", "lfs_manage_delete_vouchers", _vouchers),
}


@pytest.mark.django_db
@pytest.mark.parametrize("confirm, delete, make", DELETE_DIALOGS.values(), ids=DELETE_DIALOGS.keys())
def test_every_delete_dialog_has_the_shared_structure(authenticated_client, settings, request, confirm, delete, make):
    """Catches a delete dialog built on its own: without a title in the large modal, without the details of what is
    deleted, without the note that it is final, with Cancel on the right, a bare "Delete" button, or a form that
    posts somewhere else."""
    settings.LANGUAGE_CODE = "de"
    kwargs, query = make(request)

    response = authenticated_client.get(reverse(confirm, kwargs=kwargs), query)
    dialog = _Dialog()
    dialog.feed(response.content.decode())

    *_, cancel, submit = dialog.buttons
    assert dialog.title.endswith(" löschen")
    assert dialog.labels, "no details of what is deleted"
    assert "Dies kann nicht rückgängig gemacht werden." in " ".join(" ".join(dialog.text).split())
    assert (cancel["type"], cancel["text"], "data-bs-dismiss" in cancel) == ("button", "Abbrechen", True)
    assert (submit["type"], submit["text"]) == ("submit", dialog.title)
    form = dialog.forms.get(submit.get("form"), {})
    assert (form.get("method"), form.get("action")) == ("post", reverse(delete, kwargs=kwargs))


@pytest.mark.django_db
def test_images_delete_dialog_opens_in_the_large_modal_whose_title_it_fills(authenticated_client):
    """Loaded into the small modal, the dialog's title went to the large one: the header stayed empty."""
    confirm_url = reverse("lfs_manage_images_delete_confirm")
    Image.objects.create(title="Logo")

    page_html = authenticated_client.get(reverse("lfs_manage_images_list")).content.decode()
    button = re.search(r'hx-get="%s"\s+hx-target="#([\w-]+)"' % re.escape(confirm_url), page_html)
    dialog = authenticated_client.get(confirm_url, {"images": ["1"]}).content.decode()
    title = re.search(r'id="([\w-]+)"[^>]*hx-swap-oob', dialog)

    assert button.group(1).replace("modal-body", "") == title.group(1).replace("modal-title", "")
