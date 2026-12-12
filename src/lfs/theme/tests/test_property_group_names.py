"""Property group names are the shop team's working names (e.g. "amerikanische Längen") and never reach customers."""

import pytest
from django.contrib.sites.models import Site
from django.core import mail
from django.core.management import call_command
from django.urls import reverse
from django.utils import translation

from lfs.addresses.models import Address
from lfs.catalog.models import Product, ProductPropertyValue, Property, PropertyGroup, PropertyOption
from lfs.catalog.settings import PRODUCT_WITH_VARIANTS, PROPERTY_SELECT_FIELD, PROPERTY_VALUE_TYPE_VARIANT, VARIANT
from lfs.core.signals import order_paid
from lfs.order.models import Order, OrderItem
from lfs.order.settings import PAID

GROUP_NAME = "amerikanische Längen"


@pytest.fixture
def variant(db):
    """A decking board variant whose length lies in a property group with an internal name."""
    call_command("loaddata", "lfs_shop.xml", verbosity=0)
    board = Product.objects.create(
        name="Terrassendiele", slug="terrassendiele", sub_type=PRODUCT_WITH_VARIANTS, active=True
    )
    variant = Product.objects.create(
        name="Terrassendiele 2,15 m",
        slug="terrassendiele-215",
        sub_type=VARIANT,
        parent=board,
        active=True,
        price=22.23,
    )
    group = PropertyGroup.objects.create(name=GROUP_NAME)
    length = Property.objects.create(name="Länge amerikanisch", title="Länge", type=PROPERTY_SELECT_FIELD, unit="m")
    group.properties.add(length)
    option = PropertyOption.objects.create(property=length, name="2,15")
    ProductPropertyValue.objects.create(
        product=variant,
        parent_id=board.id,
        property=length,
        property_group=group,
        value=str(option.id),
        type=PROPERTY_VALUE_TYPE_VARIANT,
    )
    return variant


@pytest.fixture
def order(variant, settings):
    settings.EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
    Site.objects.update_or_create(id=settings.SITE_ID, defaults={"domain": "shop.example", "name": "shop"})
    address = Address.objects.create()
    order = Order.objects.create(
        invoice_address=address,
        shipping_address=address,
        state=PAID,
        price=22.23,
        customer_email="erika@example.invalid",
    )
    OrderItem.objects.create(
        order=order,
        product=variant,
        product_name=variant.name,
        product_amount=1,
        product_price_gross=22.23,
        price_gross=22.23,
    )
    return order


def test_thank_you_page_shows_the_length_without_the_group_name(client, order):
    session = client.session
    session["order"] = order.pk
    session.save()

    with translation.override("de"):
        html = client.get(reverse("lfs_thank_you")).content.decode()

    assert "Länge: 2,15 m" in html
    assert GROUP_NAME not in html


def test_order_mail_shows_the_length_without_the_group_name(order):
    with translation.override("de"):
        order_paid.send(sender=order, request=None)

    [message] = [m for m in mail.outbox if m.to == ["erika@example.invalid"]]
    html = message.alternatives[0][0]
    assert "Länge: 2,15 m" in html
    assert GROUP_NAME not in html
