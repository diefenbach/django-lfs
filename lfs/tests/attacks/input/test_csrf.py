"""Cross-site request forgery: a foreign page makes a logged-in customer's or manager's browser send a POST to the
shop. Every view must refuse a POST without a valid CSRF token, and nothing may change.

The first tests walk the whole URLconf, so a view added later is checked without touching this file. The others
attack the views that change the most important data and check the database, with a control request that proves the
same POST with a token does change it.
"""

import itertools
from collections.abc import Callable, Iterator

import pytest
from django.contrib.auth.models import User
from django.contrib.contenttypes.models import ContentType
from django.core import mail
from django.test import Client
from django.urls import URLPattern, URLResolver, get_resolver, resolve
from django.urls.exceptions import Resolver404
from django.utils.regex_helper import normalize
from reviews.models import Review

from lfs.cart.models import Cart, CartItem
from lfs.catalog.models import Product
from lfs.customer.models import Customer
from lfs.order.models import Order
from lfs.order.settings import SENT, SUBMITTED

from .conftest import with_token

# Views that may take a POST without a CSRF token, with the reason. Payment providers' callbacks (e.g. PayPal's IPN)
# come from the provider's server without the customer's cookies and are verified with the provider; tests.settings
# installs none of them, so the list is empty. Add a view here only with such a reason.
CSRF_EXEMPT_ALLOWED: dict[str, str] = {}

# Values tried for the URL parameters until the sample path resolves to the view again ("auth" for the admin's app
# list, whose parameter only takes app labels).
PARAM_CANDIDATES = ["1", "x", "auth"]


def _patterns(resolver: URLResolver, parts: tuple = ()) -> Iterator[tuple[tuple, URLPattern]]:
    """Yield every view's URL pattern with the patterns of the includes that lead to it."""
    for pattern in resolver.url_patterns:
        if isinstance(pattern, URLResolver):
            yield from _patterns(pattern, parts + (pattern.pattern,))
        else:
            yield parts + (pattern.pattern,), pattern


def _sample_path(parts: tuple, view: URLPattern) -> str | None:
    """A path that resolves to ``view``: its pattern with the parameters filled in, or None if none of the
    candidates fit."""
    formats, params = [], []
    for part in parts:
        fmt, names = normalize(part.regex.pattern)[0]
        formats.append(fmt)
        params.extend(names)
    template = "/" + "".join(formats)
    for values in itertools.product(PARAM_CANDIDATES, repeat=len(params)):
        path = template % dict(zip(params, values))
        try:
            match = resolve(path)
        except Resolver404:
            continue
        if match.func is view.callback:
            return path
    return None


def _views() -> list[tuple[str, str, Callable]]:
    """Every view of the URLconf as (id, sample path, callback); the path is None if it could not be built."""
    views = []
    for parts, view in _patterns(get_resolver()):
        route = "".join(str(part) for part in parts)
        views.append((view.name or route, _sample_path(parts, view), view.callback))
    return views


VIEWS = _views()


def _is_csrf_refusal(response) -> bool:
    """Whether the response is Django's refusal of a request without a valid CSRF token (the view did not run)."""
    return response.status_code == 403 and b"CSRF verification failed" in response.content


def test_a_sample_url_can_be_built_for_every_view():
    """Without a path, the walk below would skip a view; give its parameter a matching value in PARAM_CANDIDATES."""
    assert [name for name, path, _ in VIEWS if path is None] == []


def test_only_the_justified_views_are_csrf_exempt():
    exempt = {name for name, _, callback in VIEWS if getattr(callback, "csrf_exempt", False)}

    assert exempt == set(CSRF_EXEMPT_ALLOWED)


@pytest.mark.django_db
@pytest.mark.parametrize("name, path", [(name, path) for name, path, _ in VIEWS if path], ids=lambda v: v)
def test_a_forged_post_without_token_is_refused_by_every_view(manager_client, name, path):
    """A logged-in superuser's browser posts to every URL of the shop, the management and the admin."""
    if name in CSRF_EXEMPT_ALLOWED:
        pytest.skip(CSRF_EXEMPT_ALLOWED[name])

    response = manager_client.post(path, {"name": "forged", "action": "add-to-cart"})

    assert _is_csrf_refusal(response), f"{path} answered {response.status_code} to a POST without CSRF token"


@pytest.mark.django_db
def test_a_forged_post_with_a_wrong_token_is_refused(customer_client, product):
    with_token(customer_client)

    response = customer_client.post(
        "/add-to-cart/", {"csrfmiddlewaretoken": "x" * 64, "action": "add-to-cart", "product_id": product.id}
    )

    assert _is_csrf_refusal(response)
    assert CartItem.objects.get().amount == 1


# Shop: the customer is logged in and has the product once in the cart. Each attack is sent as a POST without token
# ("forged"), as a GET with the same data ("get", which carries no token: an <img> on any page sends it), and as a
# POST with token ("control"), which proves that the request changes the data at all.

HOW = ["forged", "get", "control"]


def _send(client: Client, path: str, data: dict, how: str) -> None:
    """Send ``data`` to ``path`` the way ``how`` names (see HOW)."""
    if how == "get":
        client.get(path, data)
    else:
        client.post(path, data | (with_token(client) if how == "control" else {}))


@pytest.mark.django_db
@pytest.mark.parametrize("how", HOW)
def test_forged_add_to_cart_does_not_change_the_cart(customer_client, product, how):
    _send(customer_client, "/add-to-cart/", {"action": "add-to-cart", "product_id": product.id, "quantity": "5"}, how)

    assert CartItem.objects.get().amount == (6 if how == "control" else 1)


@pytest.mark.django_db
@pytest.mark.parametrize("how", HOW)
def test_forged_add_accessory_to_cart_does_not_change_the_cart(customer_client, product, how):
    _send(customer_client, f"/add-accessory-to-cart/{product.id}/", {"quantity": "5"}, how)

    assert CartItem.objects.get().amount == (6 if how == "control" else 1)


@pytest.mark.django_db
@pytest.mark.parametrize("how", HOW)
def test_forged_refresh_cart_keeps_the_items(customer_client, customer, how):
    """refresh_cart reads a missing amount as 0, so a request without any amount deletes every item."""
    _send(customer_client, "/refresh-cart/", {}, how)

    assert CartItem.objects.exists() is (how != "control")


@pytest.mark.django_db
@pytest.mark.parametrize("how", HOW)
def test_forged_delete_cart_item_keeps_the_item(customer_client, customer, how):
    item = CartItem.objects.get()

    _send(customer_client, f"/delete-cart-item/{item.id}/", {}, how)

    assert CartItem.objects.filter(pk=item.pk).exists() is (how != "control")


@pytest.mark.django_db
@pytest.mark.parametrize(
    "how",
    [
        "forged",
        pytest.param(
            "get", marks=pytest.mark.xfail(strict=True, reason="delete_voucher accepts GET, its link in the theme too")
        ),
        "control",
    ],
)
def test_forged_delete_voucher_keeps_the_voucher(customer_client, customer, how):
    session = customer_client.session
    session["voucher"] = "TEN"
    session.save()

    _send(customer_client, "/checkout/delete-voucher", {}, how)

    assert customer_client.session["voucher"] == ("" if how == "control" else "TEN")


@pytest.mark.django_db
@pytest.mark.parametrize("how", HOW)
def test_forged_check_and_pay_places_no_order(customer_client, how):
    _send(customer_client, "/checkout/check-and-pay", {}, how)

    assert Order.objects.count() == (1 if how == "control" else 0)
    assert len(mail.outbox) == (1 if how == "control" else 0)


@pytest.mark.django_db
@pytest.mark.parametrize("how", HOW)
def test_forged_address_change_keeps_the_customers_address(customer_client, customer, how):
    data = {
        "invoice-firstname": "Mallory",
        "invoice-lastname": "Evil",
        "invoice-line1": "Attacker Road 1",
        "invoice-city": "Evilcity",
        "invoice-code": "12345",
        "invoice-country": "DE",
        "invoice-email": "mallory@evil.example",
        "invoice-phone": "1",
        "shipping-firstname": "Mallory",
        "shipping-lastname": "Evil",
        "shipping-line1": "Attacker Road 1",
        "shipping-city": "Evilcity",
        "shipping-code": "12345",
        "shipping-country": "DE",
    }

    _send(customer_client, "/my-addresses/", data, how)

    customer = Customer.objects.get(pk=customer.pk)
    assert customer.selected_shipping_address.line1 == ("Attacker Road 1" if how == "control" else "Street 42")


@pytest.mark.django_db
@pytest.mark.parametrize("how", HOW)
def test_forged_email_change_keeps_the_login(customer_client, customer, how):
    _send(customer_client, "/my-email/", {"email": "mallory@evil.example"}, how)

    expected = "mallory@evil.example" if how == "control" else "joe@example.com"
    assert User.objects.get(pk=customer.user.pk).email == expected


@pytest.mark.django_db
@pytest.mark.parametrize("how", HOW)
def test_forged_password_change_keeps_the_password(customer_client, customer, how):
    data = {"old_password": "bloggs", "new_password1": "Ev1l-Pa55word!", "new_password2": "Ev1l-Pa55word!"}

    _send(customer_client, "/my-password/", data, how)

    assert User.objects.get(pk=customer.user.pk).check_password("Ev1l-Pa55word!") is (how == "control")


@pytest.mark.django_db
@pytest.mark.parametrize("how", HOW)
def test_forged_contact_form_sends_no_mail(customer_client, how):
    _send(customer_client, "/contact", {"name": "Mallory", "email": "mallory@evil.example", "message": "Spam"}, how)

    assert len(mail.outbox) == (1 if how == "control" else 0)


@pytest.mark.django_db
@pytest.mark.parametrize("how", HOW)
def test_forged_review_is_not_saved(customer_client, product, how):
    ctype = ContentType.objects.get_for_model(Product)
    data = {"content_type_id": ctype.id, "content_id": product.id, "comment": "Bad", "score": "1.0"}

    _send(customer_client, f"/reviews/add/{ctype.id}/{product.id}/", data, how)

    assert Review.objects.count() == (1 if how == "control" else 0)


@pytest.mark.django_db
@pytest.mark.parametrize("how", HOW)
def test_forged_login_does_not_log_the_victim_into_the_attackers_account(shop, how):
    """Login CSRF: the victim would afterwards enter their addresses into the attacker's account."""
    User.objects.create_user(username="mallory@evil.example", email="mallory@evil.example", password="secret")
    victim = Client(enforce_csrf_checks=True)

    _send(victim, "/login/", {"action": "login", "username": "mallory@evil.example", "password": "secret"}, how)

    assert ("_auth_user_id" in victim.session) is (how == "control")


# Management: a logged-in manager visits the attacker's page.


@pytest.mark.django_db
@pytest.mark.parametrize("token", [False, True], ids=["forged", "control"])
def test_forged_product_deletion_keeps_the_product(manager_client, product, token):
    manager_client.post(f"/manage/product/delete/{product.id}/", with_token(manager_client) if token else {})

    assert Product.objects.filter(pk=product.pk).exists() is not token


@pytest.mark.django_db
@pytest.mark.parametrize("token", [False, True], ids=["forged", "control"])
def test_forged_order_state_change_keeps_the_state(manager_client, customer_client, token):
    customer_client.post("/checkout/check-and-pay", with_token(customer_client))
    order = Order.objects.get()
    assert order.state == SUBMITTED

    manager_client.post(
        "/manage/orders/change-state/",
        {"order-id": order.id, "new-state": SENT} | (with_token(manager_client) if token else {}),
    )

    assert Order.objects.get().state == (SENT if token else SUBMITTED)


@pytest.mark.django_db
@pytest.mark.parametrize("token", [False, True], ids=["forged", "control"])
def test_forged_cart_deletion_keeps_the_cart(manager_client, customer, token):
    cart = Cart.objects.get()

    manager_client.post(f"/manage/cart/{cart.id}/delete", with_token(manager_client) if token else {})

    assert Cart.objects.filter(pk=cart.pk).exists() is not token


@pytest.mark.django_db
@pytest.mark.parametrize("token", [False, True], ids=["forged", "control"])
def test_forged_new_superuser_via_admin_is_not_created(manager_client, token):
    data = {"username": "mallory", "password1": "Ev1l-Pa55word!", "password2": "Ev1l-Pa55word!"}

    manager_client.post("/admin/auth/user/add/", data | (with_token(manager_client) if token else {}))

    assert User.objects.filter(username="mallory").exists() is token


# GET requests carry no CSRF token: a view that changes data on GET can be triggered by an <img> on any page.


@pytest.mark.django_db
def test_forged_get_logout_keeps_the_customer_logged_in(customer_client):
    customer_client.get("/logout/")

    assert "_auth_user_id" in customer_client.session


@pytest.mark.django_db
def test_forged_get_to_the_product_form_dispatcher_does_not_change_the_cart(customer_client, product):
    """The product form's dispatcher passes an add-to-cart on to add_to_cart, so a GET must not get through there."""
    customer_client.get("/product-form-dispatcher/", {"action": "add-to-cart", "product_id": product.id})

    assert CartItem.objects.get().amount == 1
