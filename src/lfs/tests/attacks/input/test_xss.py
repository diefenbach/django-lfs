"""Cross-site scripting: a customer types HTML and JavaScript into every field they control (names, company,
addresses, order message, review, search, voucher, contact form). Every page that shows the input again, in the shop,
in the management and in the mails, must show it as text, never as markup.

The data goes in through the real forms; the pages are fetched as the customer or the shop manager would see them.
Each check also asserts that the escaped input is on the page, so a page that simply leaves it out does not pass
by accident.
"""

import time

import pytest
from django.contrib.contenttypes.models import ContentType
from django.core import mail
from django.test import Client
from django.utils.html import escape
from reviews.models import Review

from lfs.cart.models import CartItem
from lfs.catalog.models import GroupsPropertiesRelation, Product, Property, PropertyGroup
from lfs.catalog.settings import CONFIGURABLE_PRODUCT, PROPERTY_TEXT_FIELD
from lfs.contact.forms import sign_form_start
from lfs.customer.models import Customer
from lfs.order.models import Order

from .conftest import PAYLOADS, with_token

pytestmark = pytest.mark.django_db


def assert_escaped(content: bytes | str, payload: str) -> None:
    """The payload is on the page, but only as text."""
    if isinstance(content, bytes):
        content = content.decode()
    assert payload not in content, "the attacker's markup is output unescaped"
    assert escape(payload) in content, "the page does not show the attacker's input at all"


def _address(prefix: str, payload: str) -> dict[str, str]:
    """Address form data with the payload in every free-text field long enough for it (not the phone)."""
    values = {
        "firstname": payload,
        "lastname": payload,
        "company_name": payload,
        "line1": payload,
        "line2": payload,
        "city": payload,
        "code": "20095",
        "country": "DE",
        "email": "mallory@example.com",
        "phone": "040 1234",
    }
    return {f"{prefix}-{key}": value for key, value in values.items()}


@pytest.fixture(params=PAYLOADS, ids=["script", "img"])
def payload(request: pytest.FixtureRequest) -> str:
    return request.param


@pytest.fixture
def attacker_order(customer_client: Client, customer: Customer, payload: str) -> Order:
    """The customer fills in the checkout with the payload in all address fields and the order message, places the
    order."""
    token = with_token(customer_client)
    data = _address("invoice", payload) | _address("shipping", payload) | {"no_shipping": "on"}
    assert customer_client.post("/checkout/addresses", data | token).status_code == 302
    assert customer_client.post("/checkout/payment-and-shipping", token).status_code == 302
    response = customer_client.post("/checkout/check-and-pay", {"message": payload} | token)
    assert response["Location"] == "/thank-you/"
    return Order.objects.get()


# The shop, as the attacking customer sees it. The thank-you page and the order list show no field the customer
# typed (only number, date, price and methods), so they are not checked.


@pytest.mark.parametrize("url", ["/my-order/{id}/", "/my-addresses/"])
def test_order_fields_are_escaped_in_the_customer_account(customer_client, attacker_order, payload, url):
    assert_escaped(customer_client.get(url.format(id=attacker_order.id)).content, payload)


@pytest.mark.parametrize("url", ["/checkout/addresses", "/checkout/check-and-pay"])
def test_address_fields_are_escaped_in_the_checkout(customer_client, customer, payload, url):
    data = _address("invoice", payload) | _address("shipping", payload) | {"no_shipping": "on"}
    customer_client.post("/checkout/addresses", data | with_token(customer_client))
    assert Customer.objects.get(pk=customer.pk).selected_invoice_address.firstname == payload

    assert_escaped(customer_client.get(url).content, payload)


def test_order_fields_are_escaped_in_the_order_received_mail(attacker_order, payload):
    (received,) = mail.outbox
    html, _ = received.alternatives[0]

    assert_escaped(html, payload)


def test_order_message_is_kept_as_text(attacker_order, payload):
    """The escaping happens at output; the stored data is what the customer typed."""
    assert attacker_order.message == payload
    assert attacker_order.invoice_address.firstname == payload


# The management, as the shop manager sees the attacker's data.


@pytest.mark.parametrize(
    "url",
    ["/manage/orders/", "/manage/order/{order}/", "/manage/customers/", "/manage/customer/{customer}/"],
)
def test_order_fields_are_escaped_in_the_management(manager_client, attacker_order, payload, url):
    customer = Customer.objects.get(user=attacker_order.user)

    response = manager_client.get(url.format(order=attacker_order.id, customer=customer.id))

    assert_escaped(response.content, payload)


def test_order_fields_are_escaped_when_the_manager_resends_the_mail(manager_client, attacker_order, payload):
    mail.outbox.clear()

    manager_client.post(f"/manage/order/{attacker_order.id}/send/", with_token(manager_client))

    (received,) = mail.outbox
    assert_escaped(received.alternatives[0][0], payload)


# Configurable products: the customer types free text into a text property, which goes into the cart and the order.
# The management's cart pages show no customer input (only the user's login and the product names).


@pytest.fixture
def engraving_in_cart(customer_client: Client, customer: Customer, product: Product, payload: str) -> CartItem:
    """The customer adds a configurable sign with the payload as engraving (a text property) to the cart."""
    product.sub_type = CONFIGURABLE_PRODUCT
    product.save()
    group = PropertyGroup.objects.create(name="Signs")
    group.products.add(product)
    engraving = Property.objects.create(
        name="Engraving", title="Engraving", type=PROPERTY_TEXT_FIELD, configurable=True
    )
    GroupsPropertiesRelation.objects.create(group=group, property=engraving, position=1)
    data = {"action": "add-to-cart", "product_id": product.id, f"property-{group.id}-{engraving.id}": payload}
    customer_client.post("/add-to-cart/", data | with_token(customer_client))
    item = CartItem.objects.get(properties__value=payload)
    return item


@pytest.mark.parametrize("url", ["/cart/", "/checkout/check-and-pay"])
def test_text_property_is_escaped_in_the_shop(customer_client, engraving_in_cart, payload, url):
    assert_escaped(customer_client.get(url).content, payload)


def test_text_property_is_escaped_in_the_order(customer_client, manager_client, engraving_in_cart, payload):
    customer_client.post("/checkout/check-and-pay", with_token(customer_client))
    order = Order.objects.get()

    assert_escaped(customer_client.get(f"/my-order/{order.id}/").content, payload)
    assert_escaped(manager_client.get(f"/manage/order/{order.id}/").content, payload)
    assert_escaped(mail.outbox[0].alternatives[0][0], payload)


# Reviews: written by any visitor, shown on the product page and in the management.


@pytest.fixture
def attacker_review(product: Product, payload: str) -> Review:
    """An anonymous visitor writes a review with the payload as name and comment."""
    visitor = Client(enforce_csrf_checks=True)
    ctype = ContentType.objects.get_for_model(Product)
    data = {
        "content_type_id": ctype.id,
        "content_id": product.id,
        "user_name": payload,
        "comment": payload,
        "score": "1.0",
    }
    visitor.post(f"/reviews/add/{ctype.id}/{product.id}/", data | with_token(visitor))
    return Review.objects.get()


def test_review_is_escaped_on_the_product_page(client, attacker_review, product, payload):
    assert_escaped(client.get(f"/product/{product.slug}/").content, payload)


@pytest.mark.parametrize("url", ["/manage/reviews/", "/manage/review/{id}/"])
def test_review_is_escaped_in_the_management(manager_client, attacker_review, payload, url):
    assert_escaped(manager_client.get(url.format(id=attacker_review.id)).content, payload)


def test_review_is_escaped_in_the_mail_to_the_shop(attacker_review, payload):
    (notification,) = mail.outbox

    assert_escaped(notification.alternatives[0][0], payload)


# Reflected input: search, voucher and contact form.


def test_search_query_is_escaped_on_the_results_page(client, shop, payload):
    assert_escaped(client.get("/search/", {"q": payload}).content, payload)


def test_search_query_is_escaped_in_the_live_search(client, product, payload):
    """The live search answers with HTML inside JSON, which the page inserts as it is. A product whose name contains
    the query makes the search find something, so the results (with the query) are rendered."""
    Product.objects.filter(pk=product.pk).update(name=f"Spade {payload}")

    response = client.get("/livesearch/", {"q": payload})

    html = response.json()["products"]
    assert_escaped(html, payload)


def test_voucher_code_is_not_reflected_into_the_checkout(customer_client, payload):
    response = customer_client.post("/checkout/set-voucher", {"voucher": payload} | with_token(customer_client))

    data = response.json()
    assert data["is_valid_voucher"] is False
    for html in (data["cart"], data["voucher_inline"]):
        assert payload not in html
    assert payload not in customer_client.get("/checkout/check-and-pay").content.decode()


def test_contact_form_input_is_escaped_in_the_mail_to_the_shop(client, shop, payload):
    data = {
        "name": payload,
        "email": "mallory@example.com",
        "message": payload,
        "started": sign_form_start(time.time() - 10),
    }

    client.post("/contact/", data)

    (contact,) = mail.outbox
    assert_escaped(contact.alternatives[0][0], payload)


def test_contact_form_input_is_escaped_when_the_form_is_shown_again(client, shop, payload):
    response = client.post("/contact/", {"name": payload, "email": "not an e-mail", "message": payload})

    assert response.status_code == 200
    assert_escaped(response.content, payload)
