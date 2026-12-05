"""Malformed input: an attacker (or a scanner) sends ids that are not numbers, unknown codes, null bytes, very long
values and unicode to the shop's views. The shop must answer with a page or a client error (4xx), never with a
server error (500), and must not change the customer's cart or addresses.

A 500 leaks nothing here (DEBUG is off), but every one writes an error with a traceback to the log and to the error
mails, so a scanner can flood them and hide real errors; the views below that fail are marked xfail.
"""

import pytest
from django.contrib.auth.models import User
from django.core import mail
from django.test import Client

from lfs.cart.models import CartItem
from lfs.catalog.models import Product
from lfs.catalog.settings import QUANTITY_FIELD_DECIMAL_2, QUANTITY_FIELD_INTEGER
from lfs.customer.models import Customer

from .conftest import with_token

pytestmark = pytest.mark.django_db

TODO = "see todo 2026-12-05 attack tests"
NULL = "a\x00b"
UNICODE = "日本‮ä\U0001f600"
LONG = "x" * 10_000


def _xfail(reason: str):
    return pytest.mark.xfail(strict=True, reason=f"{reason}, {TODO}")


# (method, path, data, xfail mark or None). The path's ids exist only where the request needs a real object.
JUNK_REQUESTS = [
    pytest.param(
        "post",
        "/add-to-cart/",
        {"action": "add-to-cart", "product_id": "abc"},
        marks=_xfail("lfs_get_object raises ValueError for a non-numeric id (500 instead of 404)"),
        id="add-to-cart-product-id-not-a-number",
    ),
    pytest.param(
        "get",
        "/product-form-dispatcher/",
        {"product_id": "abc"},
        marks=_xfail("lfs_get_object raises ValueError for a non-numeric id (500 instead of 404)"),
        id="product-form-dispatcher-product-id-not-a-number",
    ),
    pytest.param(
        "get",
        "/file/abc/",
        {},
        marks=_xfail("lfs_get_object raises ValueError for a non-numeric id (500 instead of 404)"),
        id="file-download-id-not-a-number",
    ),
    pytest.param(
        "post",
        "/select-variant/",
        {"variant_id": "999"},
        marks=_xfail("select_variant uses Product.objects.get without 404 (500 for an unknown variant)"),
        id="select-variant-unknown-id",
    ),
    pytest.param(
        "post",
        "/select-variant-from-properties/",
        {"product_id": "abc"},
        marks=_xfail("select_variant_from_properties raises ValueError for a non-numeric product id"),
        id="select-variant-from-properties-id-not-a-number",
    ),
    pytest.param(
        "get",
        "/calculate-price/999/",
        {},
        marks=_xfail("calculate_price uses Product.objects.get without 404 (500 for an unknown product)"),
        id="calculate-price-unknown-product",
    ),
    pytest.param(
        "get",
        "/calculate-packing/999/",
        {},
        marks=_xfail("calculate_packing uses Product.objects.get without 404 (500 for an unknown product)"),
        id="calculate-packing-unknown-product",
    ),
    pytest.param(
        "post",
        "/set-product-number-filter/",
        {"min": "abc", "max": "1"},
        marks=_xfail("set_number_filter lets atof's NumberFormatError through for a non-numeric min/max"),
        id="number-filter-not-a-number",
    ),
    pytest.param(
        "get",
        "/contact",
        {"product_id": "abc"},
        marks=_xfail("lfs_contact's contact_form raises ValueError for a non-numeric product_id"),
        id="contact-product-id-not-a-number",
    ),
    pytest.param(
        "post",
        "/refresh-cart/",
        {"country": "zz"},
        marks=_xfail("refresh_cart uses Country.objects.get without 404 (500 for an unknown country)"),
        id="refresh-cart-unknown-country",
    ),
    pytest.param(
        "post",
        "/changed-invoice-country/",
        {"invoice-country": "zz"},
        marks=_xfail("changed_invoice_country uses Country.objects.get without 404 (500 for an unknown country)"),
        id="changed-invoice-country-unknown",
    ),
    pytest.param(
        "post",
        "/changed-shipping-country/",
        {"shipping-country": "zz"},
        marks=_xfail("changed_shipping_country uses Country.objects.get without 404 (500 for an unknown country)"),
        id="changed-shipping-country-unknown",
    ),
    pytest.param(
        "post",
        "/changed-shipping-country/",
        {},
        marks=_xfail("changed_shipping_country calls .lower() on a missing shipping-country (AttributeError)"),
        id="changed-shipping-country-missing",
    ),
    pytest.param(
        "post",
        "/changed-checkout/",
        {"payment_method": "abc"},
        marks=_xfail("changed_checkout saves a non-numeric payment_method id on the customer (ValueError)"),
        id="changed-checkout-payment-method-not-a-number",
    ),
    pytest.param(
        "get",
        "/reviews/add/999/1/",
        {},
        marks=_xfail("django-reviews add_form raises ContentType.DoesNotExist for an unknown content type"),
        id="review-form-unknown-content-type",
    ),
    pytest.param(
        "post",
        "/reviews/re-edit/",
        {"content_type_id": "abc"},
        marks=_xfail("django-reviews save returns None for an invalid form (view returned no HttpResponse)"),
        id="review-save-invalid-form",
    ),
    pytest.param(
        "post",
        "/reviews/preview/",
        {"content_type_id": "abc"},
        marks=_xfail("django-reviews preview raises ValueError for a non-numeric content type id"),
        id="review-preview-content-type-not-a-number",
    ),
    pytest.param("get", "/search/", {"q": NULL}, id="search-null-byte"),
    pytest.param("get", "/search/", {"q": UNICODE}, id="search-unicode"),
    pytest.param("get", "/search/", {"q": LONG}, id="search-long"),
    pytest.param("get", "/livesearch/", {"q": NULL + UNICODE}, id="livesearch-null-byte-unicode"),
    pytest.param("get", "/product/%E6%97%A5%E6%9C%AC-%C3%A4/", {}, id="product-unicode-slug"),
    pytest.param("get", f"/product/{LONG}/", {}, id="product-long-slug"),
    pytest.param("get", "/category-%E6%97%A5%E6%9C%AC/", {}, id="category-unicode-slug"),
    pytest.param("get", "/manufacturer-%E6%97%A5%E6%9C%AC/", {}, id="manufacturer-unicode-slug"),
    pytest.param("get", "/page/%E6%97%A5%E6%9C%AC/", {}, id="page-unicode-slug"),
    pytest.param("get", "/my-order/99999999999999999999999/", {}, id="my-order-huge-id"),
    pytest.param("post", "/delete-cart-item/99999999999999999999999/", {}, id="delete-cart-item-huge-id"),
    pytest.param("post", "/checkout/set-voucher", {"voucher": NULL + LONG}, id="voucher-null-byte-long"),
]


def _state(customer: Customer) -> tuple:
    """What a junk request must not change: the cart's items and the customer's selected addresses."""
    customer = Customer.objects.get(pk=customer.pk)
    items = sorted((item.product_id, item.amount) for item in CartItem.objects.all())
    addresses = [
        (a.firstname, a.line1, a.city, a.country_id)
        for a in (customer.selected_invoice_address, customer.selected_shipping_address)
    ]
    return items, addresses


@pytest.mark.parametrize("method, path, data", JUNK_REQUESTS)
def test_junk_input_gets_no_server_error_and_changes_nothing(customer_client, customer, method, path, data):
    customer_client.raise_request_exception = False
    before = _state(customer)
    if method == "post":
        data = data | with_token(customer_client)

    response = getattr(customer_client, method)(path, data)

    assert response.status_code < 500, repr(getattr(response, "exc_info", None) and response.exc_info[1])
    assert _state(customer) == before


INTEGER_NAN = "get_clean_quantity_value calls int() on nan/inf (500 instead of quantity 1)"
DECIMAL_NAN = "get_clean_quantity_value lets nan/inf through (nan stored as NULL, inf breaks the cart page)"


@pytest.mark.parametrize(
    "quantity_field, quantity",
    [
        *[(QUANTITY_FIELD_INTEGER, q) for q in (NULL, "-5", "abc", LONG)],
        pytest.param(QUANTITY_FIELD_INTEGER, "nan", marks=_xfail(INTEGER_NAN)),
        pytest.param(QUANTITY_FIELD_INTEGER, "1e309", marks=_xfail(INTEGER_NAN)),
        *[(QUANTITY_FIELD_DECIMAL_2, q) for q in (NULL, "-5", "abc", LONG)],
        pytest.param(QUANTITY_FIELD_DECIMAL_2, "nan", marks=_xfail(DECIMAL_NAN)),
        pytest.param(QUANTITY_FIELD_DECIMAL_2, "1e309", marks=_xfail(DECIMAL_NAN)),
    ],
)
def test_junk_quantity_puts_a_valid_amount_into_the_cart(product, quantity_field, quantity):
    product.type_of_quantity_field = quantity_field
    product.save()
    visitor = Client(enforce_csrf_checks=True, raise_request_exception=False)
    data = {"action": "add-to-cart", "product_id": product.id, "quantity": quantity}

    response = visitor.post("/add-to-cart/", data | with_token(visitor))

    assert response.status_code == 302
    (item,) = CartItem.objects.all()
    assert item.amount is not None and 1 <= item.amount < 1e9
    assert visitor.get("/cart/").status_code == 200


@_xfail(
    "an anonymous visitor's quantity nan on a decimal product is stored as NULL and breaks the management's "
    "cart and customer lists (500)"
)
@pytest.mark.parametrize("url", ["/manage/carts", "/manage/customers/"])
def test_a_visitors_nan_quantity_does_not_break_the_management_lists(manager_client, product, url):
    product.type_of_quantity_field = QUANTITY_FIELD_DECIMAL_2
    product.save()
    visitor = Client(enforce_csrf_checks=True, raise_request_exception=False)
    data = {"action": "add-to-cart", "product_id": product.id, "quantity": "nan"}
    visitor.post("/add-to-cart/", data | with_token(visitor))
    manager_client.raise_request_exception = False

    response = manager_client.get(url)

    assert response.status_code == 200


def test_a_product_with_a_unicode_slug_can_be_shown(client, product):
    Product.objects.filter(pk=product.pk).update(slug="spaten-für-日本")

    response = client.get("/product/spaten-f%C3%BCr-%E6%97%A5%E6%9C%AC/")

    assert response.status_code == 200
    assert response.context["product"] == product


@pytest.mark.parametrize("value", [NULL, LONG])
def test_login_with_null_bytes_or_long_values_logs_nobody_in(customer, value):
    client = Client(enforce_csrf_checks=True)
    data = {"action": "login", "username": f"joe{value}", "password": f"bloggs{value}"}

    response = client.post("/login/", data | with_token(client))

    assert response.status_code == 200
    assert "_auth_user_id" not in client.session


@pytest.mark.parametrize("value", [NULL, LONG + "@example.com"])
def test_registration_with_null_bytes_or_long_values_creates_no_account(shop, value):
    client = Client(enforce_csrf_checks=True)
    data = {"action": "register", "email": value, "password_1": "Sup3r-secret", "password_2": "Sup3r-secret"}

    response = client.post("/login/", data | with_token(client))

    assert response.status_code == 200
    assert User.objects.count() == 0


def test_contact_form_with_null_bytes_sends_no_mail(client, shop):
    response = client.post("/contact", {"name": NULL, "email": "a@example.com", "message": NULL})

    assert response.status_code == 200
    assert mail.outbox == []


def test_contact_form_with_a_header_injection_in_the_e_mail_sends_no_mail(client, shop):
    """The e-mail becomes the From header; a line break would add headers (e.g. Bcc) to the mail."""
    data = {"name": "Mallory", "email": "a@example.com\r\nBcc: victim@example.com", "message": "Hi"}

    response = client.post("/contact", data)

    assert response.status_code == 200
    assert mail.outbox == []


def test_address_with_null_bytes_is_refused(customer_client, customer):
    before = _state(customer)
    data = {
        "invoice-firstname": NULL,
        "invoice-lastname": "Doe",
        "invoice-line1": NULL,
        "invoice-city": "Berlin",
        "invoice-code": "10115",
        "invoice-country": "DE",
        "invoice-email": "joe@example.com",
        "invoice-phone": "1",
    }

    response = customer_client.post("/my-addresses/", data | with_token(customer_client))

    assert response.status_code == 200
    assert _state(customer) == before
