"""An anonymous visitor or a logged-in customer without the right to manage the shop requests every URL of the
management interface with GET and POST, filled with the ids of objects that really exist. The shop sends them to the
login or refuses the request, shows no management page, and changes nothing in the database.

The URLs are read from the management's URLconf, so a new management URL is attacked without changing this file.
Every object the URLs can name is created with the id 1, so every integer argument names an existing object."""

from collections.abc import Iterator
from decimal import Decimal

import pytest
from django.contrib.auth.models import User
from django.contrib.contenttypes.models import ContentType
from django.test import Client
from django.urls import URLPattern, URLResolver, reverse
from django.utils import timezone
from portlets.models import PortletAssignment, Slot
from reviews.models import Review

import lfs.manage.urls
from lfs.addresses.models import Address
from lfs.cart.models import Cart, CartItem
from lfs.catalog.models import (
    Category,
    DeliveryTime,
    File,
    Image,
    Product,
    Property,
    PropertyGroup,
    PropertyOption,
    StaticBlock,
)
from lfs.catalog.settings import DELIVERY_TIME_UNIT_DAYS
from lfs.core.models import Action, ActionGroup, Country
from lfs.customer.models import Customer
from lfs.customer_tax.models import CustomerTax
from lfs.discounts.models import Discount
from lfs.manufacturer.models import Manufacturer
from lfs.marketing.models import FeaturedProduct, Topseller
from lfs.order.models import Order, OrderItem
from lfs.page.models import Page
from lfs.payment.models import PaymentMethod, PaymentMethodPrice
from lfs.portlet.models import TextPortlet
from lfs.shipping.models import ShippingMethod, ShippingMethodPrice
from lfs.tax.models import Tax
from lfs.tests.attacks.access.helpers import database_snapshot
from lfs.voucher.models import Voucher, VoucherGroup

pytestmark = pytest.mark.django_db

# Values for URL arguments that are not ids; integer arguments get the id 1 of the objects created below.
TEXT_ARGUMENTS = {"filter_type": "today", "ordering": "name"}

# Posted with every POST: what a form of the management would send to change or delete something.
POST_DATA = {
    "name": "hacked",
    "title": "hacked",
    "slug": "hacked",
    "rate": "1",
    "price": "1",
    "active": "on",
    "action": "delete",
    "state": "5",
    "product_ids": "1",
    "product-1": "on",
    "delete-1": "on",
    "ids": "1",
    "order_id": "1",
    "category_id": "1",
}


def management_urls(patterns: list = lfs.manage.urls.urlpatterns) -> Iterator[str]:
    """Yield the path of every named URL of the management interface, with 1 for integer arguments."""
    for pattern in patterns:
        if isinstance(pattern, URLResolver):
            yield from management_urls(pattern.url_patterns)
        elif isinstance(pattern, URLPattern) and pattern.name:
            kwargs = {name: TEXT_ARGUMENTS.get(name, "1") for name in pattern.pattern.regex.groupindex}
            yield reverse(pattern.name, kwargs=kwargs)


URLS = sorted(set(management_urls()))


def _create(model, **fields):
    """The object of ``model`` with the id 1: the existing one of the shop's fixture, or a new one with ``fields``."""
    return model.objects.filter(pk=1).first() or model.objects.create(pk=1, **fields)


@pytest.fixture
def shop_data(shop) -> None:
    """One object with the id 1 of every kind the management's URLs name, with the relations between them."""
    tax = _create(Tax, rate=Decimal("19"))
    product = _create(Product, name="Lamp", slug="lamp", sku="lamp", price=10, tax=tax, active=True)
    category = _create(Category, name="Lights", slug="lights")
    category.products.add(product)
    _create(Manufacturer, name="Maker", slug="maker")
    _create(Page, title="About", slug="about", active=True)
    static_block = _create(StaticBlock, name="Block")
    _create(File, content=static_block, title="file.pdf")
    _create(Image, content=product, title="lamp.jpg")
    group = _create(ActionGroup, name="Group")
    _create(Action, group=group, title="Link", link="https://example.com")
    _create(DeliveryTime, min=1, max=2, unit=DELIVERY_TIME_UNIT_DAYS)
    _create(CustomerTax, rate=Decimal("7"))
    _create(Discount, name="Discount", value=Decimal("5"))
    payment_method = _create(PaymentMethod, name="Invoice", active=True)
    shipping_method = _create(ShippingMethod, name="Standard", active=True)
    _create(PaymentMethodPrice, payment_method=payment_method, price=1)
    _create(ShippingMethodPrice, shipping_method=shipping_method, price=1)
    property_group = _create(PropertyGroup, name="Sizes")
    prop = _create(Property, name="Size")
    property_group.properties.add(prop)
    _create(PropertyOption, property=prop, name="XL")
    _create(FeaturedProduct, product=product)
    _create(Topseller, product=product)
    owner = User.objects.create_user(username="owner", is_staff=True, is_superuser=True)
    voucher_group = _create(VoucherGroup, name="Vouchers", creator=owner)
    _create(Voucher, number="SECRET-VOUCHER", group=voucher_group, creator=owner, kind_of=0, value=Decimal("5"))
    user = User.objects.create_user(username="victim@example.com", email="victim@example.com")
    address = _create(Address, firstname="Victoria", line1="Street 1", country=Country.objects.get(code="de"))
    _create(Customer, user=user, selected_invoice_address=address, selected_shipping_address=address)
    cart = _create(Cart, user=user)
    _create(CartItem, cart=cart, product=product, amount=1)
    order = _create(
        Order,
        user=user,
        number="V-1001",
        price=10,
        created=timezone.now(),
        customer_email="victim@example.com",
        invoice_address=address,
        shipping_address=address,
    )
    _create(OrderItem, order=order, product=product, product_name="Lamp", product_amount=1, price_gross=10)
    _create(Review, content_type=ContentType.objects.get_for_model(Product), content_id=product.pk, score=5.0)
    portlet = _create(TextPortlet, title="Text", text="text")
    _create(
        PortletAssignment,
        slot=_create(Slot, name="Left"),
        content_type=ContentType.objects.get_for_model(Product),
        content_id=product.pk,
        portlet_type=ContentType.objects.get_for_model(TextPortlet),
        portlet_id=portlet.pk,
    )


def assert_refused(client: Client, method: str, url: str) -> None:
    """Assert that ``method`` on ``url`` sends the visitor to the login or refuses the request and changes no row in
    the database. A redirect to another management page (such as ``/manage/`` to the dashboard) is followed."""
    before = database_snapshot()

    response = client.post(url, POST_DATA) if method == "post" else client.get(url)
    while response.status_code == 302 and response["Location"].startswith("/manage/"):
        response = client.get(response["Location"])

    if response.status_code == 302:
        assert "login" in response["Location"], f"{method.upper()} {url} redirects to {response['Location']}"
    else:
        assert response.status_code in (401, 403), f"{method.upper()} {url} answered {response.status_code}"
    assert database_snapshot() == before, f"{method.upper()} {url} changed the database"


def test_the_attack_reaches_the_management_urls():
    """Without URLs the parametrized tests below would pass without attacking anything."""
    assert len(URLS) > 100


def test_every_object_the_urls_name_exists(shop_data):
    """Every integer argument names an existing object, so a view that skipped the permission check would find it."""
    for model in (Product, Category, Order, Customer, Cart, Address, Review, Voucher, PortletAssignment, Page):
        assert model.objects.filter(pk=1).exists(), model


@pytest.mark.parametrize("method", ["get", "post"])
@pytest.mark.parametrize("url", URLS)
def test_visitor_cannot_see_or_change_anything_in_the_management(client, shop_data, url, method):
    assert_refused(client, method, url)


@pytest.mark.parametrize("method", ["get", "post"])
@pytest.mark.parametrize("url", URLS)
def test_customer_cannot_see_or_change_anything_in_the_management(client, shop_data, url, method):
    client.force_login(User.objects.create_user(username="mallory@example.com"))

    assert_refused(client, method, url)


@pytest.mark.parametrize("method", ["get", "post"])
@pytest.mark.parametrize("url", URLS)
def test_staff_member_without_the_manage_permission_cannot_use_the_management(client, shop_data, url, method):
    """``is_staff`` lets a user into Django's admin, not into the shop's management."""
    client.force_login(User.objects.create_user(username="staff@example.com", is_staff=True))

    assert_refused(client, method, url)
