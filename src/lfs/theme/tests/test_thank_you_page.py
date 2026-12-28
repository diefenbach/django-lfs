"""The thank-you page after an order: the whole order once, and the ways on."""

import re

import pytest
from django.contrib.auth.models import User
from django.core.management import call_command
from django.urls import reverse
from django.utils import translation

from lfs.addresses.models import Address
from lfs.catalog.models import Product
from lfs.order.models import Order, OrderItem
from lfs.payment.models import PaymentMethod
from lfs.shipping.models import ShippingMethod


@pytest.fixture
def order(db):
    call_command("loaddata", "lfs_shop.xml", verbosity=0)
    order = Order.objects.create(
        number="1042",
        invoice_address=Address.objects.create(
            firstname="Erika", lastname="Rechnung", line1="Rechnungsweg 1", city="Köln"
        ),
        shipping_address=Address.objects.create(
            firstname="Max", lastname="Liefer", line1="Lieferstraße 2", city="Bonn"
        ),
        price=249.9,
        tax=39.9,
        shipping_price=4.9,
        payment_price=1.5,
        payment_method=PaymentMethod.objects.create(name="PayPal"),
        shipping_method=ShippingMethod.objects.create(name="Lieferung"),
    )
    OrderItem.objects.create(
        order=order, product_name="Rosenstock", product_amount=3, product_price_gross=12.5, price_gross=37.5
    )
    OrderItem.objects.create(
        order=order, product_name="Gartenschere", product_amount=1, product_price_gross=206.0, price_gross=206.0
    )
    return order


def thank_you_page(client, order=None) -> str:
    """The page as the checkout shows it: it finds the order in the session once."""
    if order is not None:
        session = client.session
        session["order"] = order.pk
        session.save()
    with translation.override("de"):
        return client.get(reverse("lfs_thank_you")).content.decode()


def test_shows_the_key_data_of_the_order(client, order):
    html = thank_you_page(client, order)

    assert "1042" in html
    assert "PayPal" in html
    assert "Lieferung" in html
    assert "249,90" in html


def test_shows_the_items_with_amount_unit_price_and_line_total(client, order):
    html = thank_you_page(client, order)

    assert "Rosenstock" in html
    assert "3 × 12,50" in html
    assert "37,50" in html
    assert "Gartenschere" in html
    assert "1 × 206,00" in html


def test_shows_subtotal_shipping_payment_total_and_tax(client, order):
    html = thank_you_page(client, order)

    assert "Zwischensumme" in html
    assert "243,50" in html
    assert "4,90" in html
    assert "1,50" in html
    assert "Inklusive MwSt." in html
    assert "39,90" in html


def test_shows_the_voucher_only_when_the_order_has_one(client, order):
    assert "Gutschein" not in thank_you_page(client, order)

    order.voucher_number = "SOMMER10"
    order.voucher_price = 10.0
    order.price = 239.9
    order.save()
    html = thank_you_page(client, order)

    assert "Gutschein (SOMMER10)" in html
    assert "-10,00" in html
    assert "239,90" in html


def test_shows_invoice_and_shipping_address(client, order):
    html = thank_you_page(client, order)

    assert "Rechnungsadresse" in html
    assert "Rechnungsweg 1" in html
    assert "Lieferadresse" in html
    assert "Lieferstraße 2" in html


def test_a_reload_shows_only_the_thanks(client, order):
    thank_you_page(client, order)

    html = thank_you_page(client)

    assert "Vielen Dank für Ihre Bestellung!" in html
    assert "1042" not in html
    assert "Rosenstock" not in html
    assert "Lieferstraße 2" not in html


def test_guests_are_sent_on_shopping_but_not_to_orders_they_cannot_see(client, order):
    html = thank_you_page(client, order)

    assert f'href="{reverse("lfs_shop_view")}"' in html
    assert f'href="{reverse("lfs_my_orders")}"' not in html


def test_customers_with_an_account_find_their_orders(client, order):
    client.force_login(User.objects.create_user("erika", password="secret"))

    html = thank_you_page(client, order)

    assert f'href="{reverse("lfs_my_orders")}"' in html


def test_shows_the_customers_message_with_its_line_breaks(client, order):
    order.message = "Bitte vor der Garage abstellen.\nDanke!"
    order.save()

    html = thank_you_page(client, order)

    assert "Ihre Nachricht an uns" in html
    assert "Bitte vor der Garage abstellen.<br>Danke!" in html


def test_escapes_html_in_the_customers_message(client, order):
    order.message = '<script>alert("x")</script>'
    order.save()

    html = thank_you_page(client, order)

    assert '<script>alert("x")</script>' not in html
    assert "&lt;script&gt;alert(&quot;x&quot;)&lt;/script&gt;" in html


def test_shows_no_message_box_without_a_message(client, order):
    html = thank_you_page(client, order)

    assert "Ihre Nachricht an uns" not in html


def item_image(html: str, name: str) -> str:
    """Return the image cell of the order item named ``name``."""
    [item] = [item for item in html.split('<div class="order-item">')[1:] if re.search(rf">\s*{name}\s*<", item)]
    return item.split('<span class="order-item-name">')[0]


def test_discounts_carry_a_tag_icon_and_items_without_image_the_image_placeholder(client, order):
    OrderItem.objects.create(
        order=order, product_name="Vorkasserabatt", product_amount=1, product_price_gross=-5.0, price_gross=-5.0
    )

    html = thank_you_page(client, order)

    assert 'class="icon icon-tag"' in item_image(html, "Vorkasserabatt")
    assert 'class="icon icon-image"' in item_image(html, "Rosenstock")
    assert "icon-tag" not in item_image(html, "Rosenstock")


def test_an_item_whose_product_was_deleted_keeps_the_image_placeholder(client, order):
    """Deleting a product empties the item's product, as a discount has none; only the negative price tells them
    apart."""
    product = Product.objects.create(name="Gießkanne", slug="giesskanne", price=19.0)
    OrderItem.objects.create(
        order=order,
        product=product,
        product_name="Gießkanne",
        product_amount=1,
        product_price_gross=19.0,
        price_gross=19.0,
    )
    product.delete()

    html = thank_you_page(client, order)

    assert 'class="icon icon-image"' in item_image(html, "Gießkanne")
    assert "icon-tag" not in item_image(html, "Gießkanne")
