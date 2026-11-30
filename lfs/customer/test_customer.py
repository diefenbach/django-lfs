"""The customer's side of the shop: logging in and out, registering, the account pages (orders, addresses, e-mail,
password), the customer that follows a visitor from session to account, and the cleanup of abandoned customers."""

import time
from io import StringIO

import pytest
from django.contrib.auth import authenticate
from django.contrib.auth.models import AnonymousUser, User
from django.contrib.sessions.backends.db import SessionStore
from django.core import mail
from django.core.cache import cache
from django.core.management import call_command
from django.test import RequestFactory
from django.urls import reverse
from django.utils import timezone

from lfs.addresses.models import Address
from lfs.cart.models import Cart
from lfs.core.models import Country
from lfs.customer import utils as customer_utils
from lfs.customer.forms import sign_form_start
from lfs.customer.models import Customer
from lfs.order.models import Order
from lfs.shipping.models import ShippingMethod

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def shop():
    """LFS's default shop: invoices to DE, AT and US, ships to DE, AT, US, NL and IE."""
    cache.clear()
    call_command("loaddata", "lfs_shop.xml", verbosity=0)


@pytest.fixture
def jane(client):
    """A registered customer, logged in, with an invoice and a shipping address."""
    user = User.objects.create_user(username="jane@example.com", email="jane@example.com", password="secret")
    de = Country.objects.get(code="de")
    invoice = Address.objects.create(firstname="Jane", lastname="Doe", city="Berlin", country=de, email="j@e.com")
    shipping = Address.objects.create(firstname="Jane", lastname="Doe", city="Hamburg", country=de)
    customer = Customer.objects.create(user=user, selected_invoice_address=invoice, selected_shipping_address=shipping)
    client.force_login(user)
    return customer


def request_for(user=None, session_key=None):
    request = RequestFactory().get("/")
    request.user = user or AnonymousUser()
    request.session = SessionStore(session_key)
    if session_key is None:
        request.session.save()
    return request


def registration(email="new@example.com", **extra):
    return {
        "action": "register",
        "email": email,
        "password_1": "secret",
        "password_2": "secret",
        "started": sign_form_start(time.time() - 10),
        **extra,
    }


def order(**fields):
    """An order with its own invoice and shipping address, as the checkout creates it."""
    return Order.objects.create(
        invoice_address=Address.objects.create(), shipping_address=Address.objects.create(), **fields
    )


def logged_in_user(client):
    return client.get(reverse("lfs_my_account")).wsgi_request.user


class TestLogin:
    def test_a_customer_logs_in_with_the_email_and_goes_to_next(self, client):
        User.objects.create_user(username="joe", email="joe@example.com", password="secret")

        response = client.post(
            reverse("lfs_login"),
            {"action": "login", "username": "joe@example.com", "password": "secret", "next": "/my-orders/"},
        )

        assert response["Location"] == "/my-orders/"
        assert "message" in response.cookies
        assert logged_in_user(client).username == "joe"

    def test_a_wrong_password_shows_the_page_with_the_error(self, client):
        User.objects.create_user(username="joe", email="joe@example.com", password="secret")

        response = client.post(
            reverse("lfs_login"), {"action": "login", "username": "joe@example.com", "password": "wrong"}
        )

        assert response.context["login_form_errors"]
        assert not response.wsgi_request.user.is_authenticated

    @pytest.mark.parametrize("next_url", ["//evil.example/", "http://evil.example/", "https:evil.example"])
    def test_next_may_not_lead_to_another_site(self, client, next_url):
        User.objects.create_user(username="joe", email="joe@example.com", password="secret")

        response = client.post(
            reverse("lfs_login"),
            {"action": "login", "username": "joe@example.com", "password": "secret", "next": next_url},
        )

        assert response["Location"] == reverse("lfs_shop_view")

    def test_logging_out(self, client, jane):
        response = client.get(reverse("lfs_logout"))

        assert response["Location"] == reverse("lfs_shop_view")
        assert not logged_in_user(client).is_authenticated


class TestRegistration:
    def test_a_visitor_registers_and_is_logged_in_with_a_customer_and_a_welcome_mail(self, client):
        email = "a-very-long-address-longer-than-thirty-characters@example.com"

        response = client.post(reverse("lfs_login"), registration(email, next="/my-account/"))

        user = User.objects.get(email=email)
        assert user.username == email
        assert response["Location"] == "/my-account/"
        assert logged_in_user(client) == user
        assert Customer.objects.get(user=user).selected_invoice_address is not None
        assert [m.to for m in mail.outbox] == [[email]]

    def test_next_may_not_lead_to_another_site(self, client):
        response = client.post(reverse("lfs_login"), registration(next="https:evil.example"))

        assert response["Location"] == reverse("lfs_shop_view")

    def test_an_address_in_use_is_refused(self, client):
        User.objects.create_user(username="taken@example.com", email="taken@example.com", password="x")

        response = client.post(reverse("lfs_login"), registration("taken@example.com"))

        assert "email" in response.context["register_form"].errors
        assert User.objects.filter(email="taken@example.com").count() == 1

    def test_an_address_in_use_is_refused_whatever_its_case(self, client):
        User.objects.create_user(username="taken@example.com", email="taken@example.com", password="x")

        response = client.post(reverse("lfs_login"), registration("Taken@Example.com"))

        assert "email" in response.context["register_form"].errors
        assert User.objects.count() == 1

    def test_different_passwords_are_refused(self, client):
        response = client.post(reverse("lfs_login"), registration(password_2="other"))

        assert "password_2" in response.context["register_form"].errors
        assert not User.objects.filter(email="new@example.com").exists()


class TestAccountPages:
    @pytest.mark.parametrize(
        "url_name", ["lfs_my_account", "lfs_my_addresses", "lfs_my_email", "lfs_my_orders", "lfs_my_password"]
    )
    def test_the_account_pages_need_a_login(self, client, url_name):
        response = client.get(reverse(url_name))

        assert response["Location"].startswith(reverse("lfs_login"))

    def test_orders_shows_only_the_own_orders_filtered_by_months(self, client, jane):
        other = User.objects.create_user(username="other", password="x")
        recent = order(user=jane.user)
        old = order(user=jane.user)
        Order.objects.filter(pk=old.pk).update(created=timezone.now() - timezone.timedelta(days=100))
        order(user=other)

        assert set(client.get(reverse("lfs_my_orders")).context["orders"]) == {recent, old}

        response = client.post(reverse("lfs_my_orders"), {"date-filter": "1"})
        assert list(response.context["orders"]) == [recent]
        assert list(client.get(reverse("lfs_my_orders")).context["orders"]) == [recent]

        response = client.post(reverse("lfs_my_orders"), {"date-filter": ""})
        assert set(response.context["orders"]) == {recent, old}

    def test_the_order_of_another_customer_is_not_shown(self, client, jane):
        own = order(user=jane.user)
        foreign = order(user=User.objects.create_user(username="other", password="x"))

        assert client.get(reverse("lfs_my_order", args=[own.id])).context["current_order"] == own
        assert client.get(reverse("lfs_my_order", args=[foreign.id])).status_code == 404

    def test_changing_the_email_changes_the_login_too(self, client, jane):
        email = "a-very-long-address-longer-than-thirty-characters@example.com"

        client.post(reverse("lfs_my_email"), {"email": email, "action": "email"})

        jane.user.refresh_from_db()
        assert (jane.user.email, jane.user.username) == (email, email)
        assert authenticate(username=email, password="secret") == jane.user

    def test_the_email_of_another_customer_is_refused(self, client, jane):
        User.objects.create_user(username="joe@example.com", email="joe@example.com", password="x")

        response = client.post(reverse("lfs_my_email"), {"email": "joe@example.com", "action": "email"})

        jane.user.refresh_from_db()
        assert "email" in response.context["email_form"].errors
        assert jane.user.email == "jane@example.com"

    def test_the_email_of_another_customer_is_refused_whatever_its_case(self, client, jane):
        User.objects.create_user(username="joe@example.com", email="joe@example.com", password="x")

        response = client.post(reverse("lfs_my_email"), {"email": "Joe@Example.com", "action": "email"})

        jane.user.refresh_from_db()
        assert "email" in response.context["email_form"].errors
        assert jane.user.email == "jane@example.com"

    def test_saving_the_own_email_in_another_case_is_fine(self, client, jane):
        response = client.post(reverse("lfs_my_email"), {"email": "Jane@Example.com", "action": "email"})

        assert response["Location"] == reverse("lfs_my_email")

    def test_saving_the_own_email_again_is_fine(self, client, jane):
        response = client.post(reverse("lfs_my_email"), {"email": "jane@example.com", "action": "email"})

        assert response["Location"] == reverse("lfs_my_email")

    def test_changing_the_password(self, client, jane):
        response = client.post(
            reverse("lfs_my_password"),
            {"old_password": "secret", "new_password1": "Neu-Passwort-7", "new_password2": "Neu-Passwort-7"},
        )

        assert response["Location"] == reverse("lfs_my_password")
        jane.user.refresh_from_db()
        assert jane.user.check_password("Neu-Passwort-7")

    def test_the_customer_stays_logged_in_after_changing_the_password(self, client, jane):
        """Django logs a session out when the password changes, unless the view updates the session's hash."""
        client.post(
            reverse("lfs_my_password"),
            {"old_password": "secret", "new_password1": "Neu-Passwort-7", "new_password2": "Neu-Passwort-7"},
        )

        response = client.get(reverse("lfs_my_password"))

        assert response.status_code == 200
        assert response.context["user"] == jane.user

    def test_a_wrong_old_password_keeps_the_password(self, client, jane):
        response = client.post(
            reverse("lfs_my_password"),
            {"old_password": "wrong", "new_password1": "Neu-Passwort-7", "new_password2": "Neu-Passwort-7"},
        )

        assert "old_password" in response.context["form"].errors
        jane.user.refresh_from_db()
        assert jane.user.check_password("secret")


def addresses(invoice_country="DE", shipping_country="NL", **extra):
    data = {
        "invoice-firstname": "Jane",
        "invoice-lastname": "Roe",
        "invoice-line1": "Hauptstr. 1",
        "invoice-city": "Berlin",
        "invoice-code": "10115",
        "invoice-country": invoice_country,
        "invoice-phone": "030 123",
        "invoice-email": "jane@example.com",
        "shipping-firstname": "Jane",
        "shipping-lastname": "Roe",
        "shipping-line1": "Damrak 1",
        "shipping-city": "Amsterdam",
        "shipping-code": "1012 AB",
        "shipping-country": shipping_country,
    }
    data.update(extra)
    return data


class TestAddresses:
    def test_the_page_shows_both_addresses(self, client, jane):
        response = client.get(reverse("lfs_my_addresses"))

        assert "Berlin" in response.context["invoice_address_inline"]
        assert "Hamburg" in response.context["shipping_address_inline"]

    def test_saving_both_addresses(self, client, jane):
        response = client.post(reverse("lfs_my_addresses"), addresses())

        assert response["Location"] == reverse("lfs_my_addresses")
        jane.refresh_from_db()
        invoice, shipping = jane.selected_invoice_address, jane.selected_shipping_address
        assert (invoice.lastname, invoice.line1, invoice.city, invoice.country.code) == (
            "Roe",
            "Hauptstr. 1",
            "Berlin",
            "de",
        )
        assert (shipping.city, shipping.zip_code, shipping.country.code) == ("Amsterdam", "1012 AB", "nl")
        assert Address.objects.count() == 2

    def test_an_incomplete_address_is_not_saved(self, client, jane):
        response = client.post(reverse("lfs_my_addresses"), addresses(**{"invoice-lastname": ""}))

        assert response.status_code == 200
        assert "message" in response.cookies
        jane.refresh_from_db()
        assert jane.selected_invoice_address.lastname == "Doe"

    @pytest.mark.parametrize("field, country, code", [("invoice", "FR", "75001"), ("shipping", "GB", "SW1A 1AA")])
    def test_a_country_the_shop_does_not_serve_is_refused(self, client, jane, field, country, code):
        data = addresses(**{f"{field}-country": country, f"{field}-code": code, f"{field}-state": "Somewhere"})

        response = client.post(reverse("lfs_my_addresses"), data)

        assert response.status_code == 200
        jane.refresh_from_db()
        assert getattr(jane, f"selected_{field}_address").country.code == "de"


class TestCustomerOfARequest:
    def test_a_visitor_gets_a_customer_with_addresses_in_the_default_country(self):
        request = request_for()

        customer = customer_utils.get_or_create_customer(request)

        assert customer.session == request.session.session_key
        assert customer.user is None
        addresses = [
            customer.selected_invoice_address,
            customer.selected_shipping_address,
            customer.default_invoice_address,
            customer.default_shipping_address,
        ]
        assert {a.country.code for a in addresses} == {"de"}
        assert len({a.pk for a in addresses}) == 4
        assert customer_utils.get_or_create_customer(request_for(session_key=request.session.session_key)) == customer

    def test_a_user_gets_the_customer_of_the_account(self, jane):
        assert customer_utils.get_customer(request_for(user=jane.user)) == jane
        assert customer_utils.get_customer(request_for()) is None

    def test_a_user_without_customer_gets_one_of_the_account(self):
        user = User.objects.create_user(username="joe", password="x")

        customer = customer_utils.get_or_create_customer(request_for(user=user))

        assert Customer.objects.get(user=user) == customer

    def test_of_several_customers_of_one_session_one_is_kept(self):
        request = request_for()
        Customer.objects.create(session=request.session.session_key)
        Customer.objects.create(session=request.session.session_key)

        customer = customer_utils.get_customer(request)

        assert list(Customer.objects.all()) == [customer]

    def test_after_login_the_visitors_customer_becomes_the_users(self):
        request = request_for()
        visitor = customer_utils.get_or_create_customer(request)
        request.user = User.objects.create_user(username="joe", password="x")

        customer_utils.update_customer_after_login(request)

        visitor.refresh_from_db()
        assert visitor.user == request.user

    def test_after_login_a_user_with_a_customer_keeps_it_with_the_visitors_shipping_method(self, jane):
        request = request_for()
        visitor = customer_utils.get_or_create_customer(request)
        express = ShippingMethod.objects.create(name="Express", active=True)
        visitor.selected_shipping_method = express
        visitor.save()
        request.user = jane.user

        customer_utils.update_customer_after_login(request)

        jane.refresh_from_db()
        assert jane.selected_shipping_method == express
        assert not Customer.objects.filter(pk=visitor.pk).exists()


class TestCustomerModel:
    def test_the_email_is_the_users_or_else_the_invoice_addresses(self, jane):
        visitor = Customer.objects.create(selected_invoice_address=Address.objects.create(email="v@example.com"))

        assert jane.get_email_address() == "jane@example.com"
        assert visitor.get_email_address() == "v@example.com"
        assert Customer.objects.create().get_email_address() is None

        visitor.set_email_address("new@example.com")
        assert Address.objects.get(pk=visitor.selected_invoice_address.pk).email == "new@example.com"

    def test_without_shipping_address_the_invoice_address_is_shipped_to(self, jane):
        assert jane.get_selected_shipping_address().city == "Hamburg"

        jane.selected_shipping_address = None
        assert jane.get_selected_shipping_address().city == "Berlin"


class TestEmailBackend:
    def test_a_user_logs_in_with_the_email(self):
        user = User.objects.create_user(username="joe", email="joe@example.com", password="secret")

        assert authenticate(username="joe@example.com", password="secret") == user
        assert authenticate(username="joe@example.com", password="wrong") is None

    def test_the_email_may_be_typed_in_any_case(self):
        user = User.objects.create_user(username="joe", email="Joe.Doe@Example.com", password="secret")

        assert authenticate(username="joe.doe@example.com", password="secret") == user
        assert authenticate(username="JOE.DOE@EXAMPLE.COM", password="secret") == user

    def test_of_two_users_with_the_same_email_each_logs_in_with_the_own_password(self):
        first = User.objects.create_user(username="first", email="joe@example.com", password="one")
        second = User.objects.create_user(username="second", email="Joe@Example.com", password="two")

        assert authenticate(username="joe@example.com", password="one") == first
        assert authenticate(username="joe@example.com", password="two") == second

    def test_a_deactivated_user_cannot_log_in(self):
        User.objects.create_user(username="joe", email="joe@example.com", password="secret", is_active=False)

        assert authenticate(username="joe@example.com", password="secret") is None

    def test_a_user_with_only_a_name_and_no_email_still_logs_in_with_the_name(self, client):
        # As recommended in the installation docs and set in tests/settings.py: EmailBackend, then ModelBackend.
        user = User.objects.create_user(username="doe", email="", password="secret")

        client.post(reverse("lfs_login"), {"action": "login", "username": "doe", "password": "secret"})

        assert logged_in_user(client) == user

    def test_a_customer_logs_in_on_the_login_page_with_another_case(self, client):
        user = User.objects.create_user(username="Joe@Example.com", email="Joe@Example.com", password="secret")

        client.post(reverse("lfs_login"), {"action": "login", "username": "joe@example.com", "password": "secret"})

        assert logged_in_user(client) == user


class TestCleanup:
    def test_unregistered_customers_without_cart_or_order_are_removed_with_their_addresses(self, jane):
        idle = customer_utils.get_or_create_customer(request_for())
        with_cart = customer_utils.get_or_create_customer(request_for())
        Cart.objects.create(session=with_cart.session)
        with_order = customer_utils.get_or_create_customer(request_for())
        placed = order(session=with_order.session)
        idle.selected_invoice_address.order = placed
        idle.selected_invoice_address.save()

        call_command("cleanup_customers", stdout=StringIO())

        assert set(Customer.objects.all()) == {jane, with_cart, with_order}
        assert Address.objects.filter(customer_id=idle.pk).count() == 0
        assert Address.objects.filter(pk=idle.selected_invoice_address.pk).exists()

    def test_addresses_without_customer_or_order_are_removed_after_ten_days(self):
        old = Address.objects.create(firstname="Old")
        recent = Address.objects.create(firstname="Recent")
        ordered = Address.objects.create(firstname="Ordered", order=order())
        Address.objects.filter(pk__in=[old.pk, ordered.pk]).update(created=timezone.now() - timezone.timedelta(days=11))

        call_command("cleanup_addresses", stdout=StringIO())

        assert not Address.objects.filter(pk=old.pk).exists()
        assert Address.objects.filter(pk__in=[recent.pk, ordered.pk]).count() == 2
