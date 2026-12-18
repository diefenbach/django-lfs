"""The add dialogs of the management sit in an htmx modal and post with htmx into it: an invalid input shows the form
with its errors inside the modal instead of replacing the whole page with the modal's unstyled content, and a valid
input sends the browser to the new object's page with HX-Redirect, where the success message shows."""

import html
from dataclasses import dataclass, field
from typing import Callable

import pytest
from django.db.models import Model
from django.test import Client
from django.urls import reverse

from lfs.catalog.models import Category, DeliveryTime, Manufacturer, Property
from lfs.catalog.models import PropertyGroup, StaticBlock
from lfs.catalog.settings import DELIVERY_TIME_UNIT_DAYS
from lfs.core.models import Action, ActionGroup
from lfs.customer_tax.models import CustomerTax
from lfs.discounts.models import Discount
from lfs.discounts.settings import DISCOUNT_TYPE_ABSOLUTE
from lfs.manage.tests.test_delete_dialogs import _Dialog as DialogParser
from lfs.page.models import Page
from lfs.payment.models import PaymentMethod
from lfs.shipping.models import ShippingMethod
from lfs.tax.models import Tax
from lfs.voucher.models import VoucherGroup

pytestmark = pytest.mark.django_db


@dataclass
class Dialog:
    """An add dialog: where it posts, what it accepts and refuses, and the page of the object it creates."""

    add_url: str
    model: type[Model]
    invalid: dict[str, str]
    valid: Callable[[], dict[str, str]]
    detail_url: str
    detail_kwarg: str
    message: str
    add_kwargs: Callable[[], dict[str, int]] = field(default=dict)

    def url(self) -> str:
        """Return the URL the dialog posts to."""
        return reverse(self.add_url, kwargs=self.add_kwargs())


def a_parent_category() -> dict[str, int]:
    return {"parent_id": Category.objects.create(name="Lamps", slug="lamps").id}


DIALOGS = {
    "action": Dialog(
        "lfs_manage_add_action",
        Action,
        {"create-link": "/terms"},
        lambda: {
            "create-title": "Terms",
            "create-link": "/terms",
            "create-group": str(ActionGroup.objects.create(name="Footer").id),
        },
        "lfs_manage_action",
        "pk",
        "Action has been added.",
    ),
    "top category": Dialog(
        "lfs_manage_add_top_category",
        Category,
        {"name": "", "slug": ""},
        lambda: {"name": "Shoes", "slug": "shoes"},
        "lfs_manage_category",
        "id",
        "Category has been added.",
    ),
    "sub category": Dialog(
        "lfs_manage_add_category",
        Category,
        {"name": "", "slug": ""},
        lambda: {"name": "Shoes", "slug": "shoes"},
        "lfs_manage_category",
        "id",
        "Category has been added.",
        a_parent_category,
    ),
    "customer tax": Dialog(
        "lfs_manage_add_customer_tax",
        CustomerTax,
        {"rate": "seven"},
        lambda: {"rate": "7"},
        "lfs_manage_customer_tax",
        "id",
        "Customer tax has been added.",
    ),
    "delivery time": Dialog(
        "lfs_manage_add_delivery_time",
        DeliveryTime,
        {"create-min": "1", "create-max": "2"},
        lambda: {"create-min": "1", "create-max": "2", "create-unit": str(DELIVERY_TIME_UNIT_DAYS)},
        "lfs_manage_delivery_time",
        "pk",
        "Delivery time has been added.",
    ),
    "discount": Dialog(
        "lfs_manage_add_discount",
        Discount,
        {},
        lambda: {"name": "Spring", "value": "5", "type": str(DISCOUNT_TYPE_ABSOLUTE)},
        "lfs_manage_discount",
        "id",
        "Discount has been added.",
    ),
    "manufacturer": Dialog(
        "lfs_manage_add_manufacturer",
        Manufacturer,
        {"name": "", "slug": ""},
        lambda: {"name": "Acme", "slug": "acme"},
        "lfs_manage_manufacturer",
        "id",
        "Manufacturer has been added.",
    ),
    "page": Dialog(
        "lfs_add_page",
        Page,
        {"title": "", "slug": ""},
        lambda: {"title": "Imprint", "slug": "imprint"},
        "lfs_manage_page",
        "id",
        "Page has been added.",
    ),
    "payment method": Dialog(
        "lfs_manage_add_payment_method",
        PaymentMethod,
        {"name": ""},
        lambda: {"name": "Invoice"},
        "lfs_manage_payment_method",
        "id",
        "Payment method has been added.",
    ),
    "product tax": Dialog(
        "lfs_manage_add_tax",
        Tax,
        {"create-rate": "seven"},
        lambda: {"create-rate": "7"},
        "lfs_manage_tax",
        "pk",
        "Product tax has been added.",
    ),
    "property": Dialog(
        "lfs_add_property",
        Property,
        {"name": ""},
        lambda: {"name": "Size"},
        "lfs_manage_property",
        "id",
        "Property has been added.",
    ),
    "property group": Dialog(
        "lfs_manage_add_property_group",
        PropertyGroup,
        {"name": " "},
        lambda: {"name": "Lamps"},
        "lfs_manage_property_group",
        "id",
        "Property group has been added.",
    ),
    "shipping method": Dialog(
        "lfs_manage_add_shipping_method",
        ShippingMethod,
        {"name": ""},
        lambda: {"name": "Courier"},
        "lfs_manage_shipping_method",
        "id",
        "Shipping method has been added.",
    ),
    "static block": Dialog(
        "lfs_manage_add_static_block",
        StaticBlock,
        {"name": ""},
        lambda: {"name": "Footer"},
        "lfs_manage_static_block",
        "id",
        "Static block has been added.",
    ),
    "voucher group": Dialog(
        "lfs_manage_add_voucher_group",
        VoucherGroup,
        {"name": ""},
        lambda: {"name": "Easter"},
        "lfs_manage_voucher_group",
        "id",
        "Voucher group has been added.",
    ),
}

dialogs = pytest.mark.parametrize("dialog", DIALOGS.values(), ids=DIALOGS.keys())


@dialogs
def test_dialog_posts_with_htmx_into_the_modal(manager: Client, dialog: Dialog):
    url = dialog.url()

    content = manager.get(url).content.decode()

    assert f'hx-post="{url}"' in content
    assert 'hx-target="#modal-body-lg"' in content


@dialogs
def test_invalid_input_shows_the_errors_in_the_modal_and_creates_nothing(manager: Client, dialog: Dialog):
    url = dialog.url()
    before = dialog.model.objects.count()

    response = manager.post(url, dialog.invalid, HTTP_HX_REQUEST="true")

    content = response.content.decode()
    errors = [error for errors in response.context["form"].errors.values() for error in errors]
    assert response.status_code == 200
    assert errors and all(html.escape(error) in content for error in errors)
    assert "<html" not in content
    assert dialog.model.objects.count() == before


@dialogs
def test_valid_input_sends_the_browser_to_the_new_object_with_its_message(manager: Client, dialog: Dialog):
    url = dialog.url()
    before = set(dialog.model.objects.values_list("pk", flat=True))

    response = manager.post(url, dialog.valid(), HTTP_HX_REQUEST="true")

    [new] = dialog.model.objects.exclude(pk__in=before)
    assert response["HX-Redirect"].split("?")[0] == reverse(dialog.detail_url, kwargs={dialog.detail_kwarg: new.pk})
    assert dialog.message in manager.get(response["HX-Redirect"], follow=True).content.decode()


@dialogs
def test_dialog_has_cancel_on_the_left_and_a_button_that_says_what_it_adds(manager: Client, dialog: Dialog):
    """Catches Cancel on the right of the primary button and a bare "Save" that does not say what happens."""
    content = manager.get(dialog.url()).content.decode()
    parsed = DialogParser()
    parsed.feed(content)

    *_, cancel, submit = parsed.buttons
    assert (cancel["type"], cancel["text"], "data-bs-dismiss" in cancel) == ("button", "Cancel", True)
    assert submit["type"] == "submit"
    assert submit["text"].startswith("Add "), "the button does not say what it adds"
