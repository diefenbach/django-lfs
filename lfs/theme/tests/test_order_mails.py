"""Order mails for orders with configurable products, rendered with this theme's templates."""

import pytest
from django.contrib.sites.models import Site
from django.core import mail
from django.core.management import call_command
from django.utils import translation

from lfs.addresses.models import Address
from lfs.catalog.models import Product, Property, PropertyOption
from lfs.catalog.settings import CONFIGURABLE_PRODUCT, PROPERTY_SELECT_FIELD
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
