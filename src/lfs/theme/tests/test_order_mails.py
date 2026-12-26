"""Order mails for orders with configurable products, rendered with this theme's templates."""

import re

import pytest
from django.contrib.sites.models import Site
from django.core import mail
from django.core.management import call_command
from django.utils import translation

from lfs.addresses.models import Address
from lfs.catalog.models import Product, Property, PropertyOption
from lfs.catalog.settings import CONFIGURABLE_PRODUCT, PROPERTY_SELECT_FIELD
from lfs.core.models import Country
from lfs.core.signals import order_paid
from lfs.order.models import Order, OrderItem, OrderItemPropertyValue
from lfs.order.settings import PAID


@pytest.fixture
def paid_order(db, settings):
    """A paid order of a garden gate whose selected option adds a displayed surcharge."""
    settings.EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
    call_command("loaddata", "lfs_shop.xml", verbosity=0)
    Site.objects.update_or_create(id=settings.SITE_ID, defaults={"domain": "shop.example", "name": "shop"})
    gate = Product.objects.create(
        name="Gartentor", slug="gartentor", sub_type=CONFIGURABLE_PRODUCT, price=132.18, active=True
    )
    hinge = Property.objects.create(
        name="Anschlag", title="Anschlag", type=PROPERTY_SELECT_FIELD, configurable=True, display_price=True
    )
    right = PropertyOption.objects.create(property=hinge, name="rechts", price=25.0)
    address = Address.objects.create()
    order = Order.objects.create(
        invoice_address=address,
        shipping_address=address,
        state=PAID,
        price=157.18,
        customer_firstname="Erika",
        customer_lastname="Muster",
        customer_email="erika@example.invalid",
    )
    item = OrderItem.objects.create(
        order=order, product=gate, product_amount=1, product_name="Gartentor", product_price_gross=157.18
    )
    OrderItemPropertyValue.objects.create(order_item=item, property=hinge, value=str(right.id))
    return order


def test_paid_mail_is_sent_for_a_configurable_product_with_option_price(paid_order):
    """The mail context has no request; the option price used to crash the mail and the PayPal return."""
    with translation.override("de"):
        order_paid.send(sender=paid_order, request=None)

    [message] = [m for m in mail.outbox if m.to == ["erika@example.invalid"]]
    html = message.alternatives[0][0]
    assert "Anschlag" in html and "rechts" in html
    assert "25,00" in html


def _address_block(text: str, heading: str) -> list[str]:
    """Return the lines between an address heading's underline and the next blank line of a text mail."""
    lines = text.splitlines()
    start = lines.index(heading) + 2
    return lines[start : lines.index("", start)]


def test_paid_mail_leaves_out_empty_address_fields(paid_order):
    """A private customer has no company, second line, phone, e-mail or country: no "None" and no empty lines."""
    address = paid_order.shipping_address
    address.firstname = "Erika"
    address.lastname = "Muster"
    address.line1 = "Heidestraße 17"
    address.zip_code = "51147"
    address.city = "Köln"
    address.save()

    with translation.override("en"):
        order_paid.send(sender=paid_order, request=None)

    [message] = [m for m in mail.outbox if m.to == ["erika@example.invalid"]]
    html = message.alternatives[0][0]
    expected = ["Erika Muster", "Heidestraße 17", "51147 Köln"]
    assert _address_block(message.body, "Shipping address") == expected
    assert _address_block(message.body, "Invoice address") == expected
    assert "None" not in message.body
    assert "\n\n\n" not in message.body.split("Shipping address")[1].split("Shipping method")[0]
    assert "None" not in html
    assert re.search(r"<div>\s*</div>", html) is None


def test_paid_mail_shows_all_filled_address_fields(paid_order):
    """Hiding empty fields must not hide filled ones."""
    country = Country.objects.create(code="de", name="Deutschland")
    address = paid_order.shipping_address
    address.firstname = "Erika"
    address.lastname = "Muster"
    address.company_name = "Muster GmbH"
    address.line1 = "Heidestraße 17"
    address.line2 = "Hinterhaus"
    address.zip_code = "51147"
    address.city = "Köln"
    address.country = country
    address.phone = "0221 123456"
    address.email = "rechnung@example.invalid"
    address.save()

    with translation.override("en"):
        order_paid.send(sender=paid_order, request=None)

    [message] = [m for m in mail.outbox if m.to == ["erika@example.invalid"]]
    html = message.alternatives[0][0]
    expected = [
        "Erika Muster",
        "Muster GmbH",
        "Heidestraße 17",
        "Hinterhaus",
        "51147 Köln",
        "Deutschland",
        "0221 123456",
        "rechnung@example.invalid",
    ]
    assert _address_block(message.body, "Shipping address") == expected
    assert _address_block(message.body, "Invoice address") == expected
    assert "Phone: 0221 123456" in message.body
    for value in expected[1:]:
        assert value in html


def _address_column_cell_styles(html: str) -> list[str]:
    """Return the style of every body cell inside the two-column blocks of an HTML order mail."""
    columns = html.split('class="order-address-column"')[1:]
    columns[-1] = columns[-1].split("</div>")[0]
    return [style for column in columns for style in re.findall(r'<td style="([^"]*)"', column)]


def test_paid_mail_column_cells_have_no_bottom_border(paid_order):
    """Columns are inline-blocks of different heights: a bottom border under each would not line up."""
    paid_order.invoice_address = Address.objects.create(
        firstname="Erika",
        lastname="Muster",
        line1="Heidestraße 17",
        zip_code="51147",
        city="Köln",
        phone="0221 123456",
        email="rechnung@example.invalid",
    )
    paid_order.save()

    with translation.override("en"):
        order_paid.send(sender=paid_order, request=None)

    [message] = [m for m in mail.outbox if m.to == ["erika@example.invalid"]]
    styles = _address_column_cell_styles(message.alternatives[0][0])
    assert len(styles) == 4
    assert all("border-bottom" not in style for style in styles)
    assert all("padding:8px 10px" in style for style in styles)
