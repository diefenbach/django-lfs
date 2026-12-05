"""An attacker who knows the ids of another customer's order, cart items, addresses, or account tries to see or change
them, logged in as another customer or as an anonymous visitor. The shop answers with a 404 or the login, shows none of
the victim's data, and leaves the victim's rows in the database untouched."""

import pytest
from django.contrib.auth.models import User
from django.test import Client
from django.urls import reverse

from lfs.addresses.models import Address
from lfs.cart.models import Cart, CartItem
from lfs.customer.models import Customer
from lfs.order.models import Order
from lfs.payment.settings import BY_INVOICE
from lfs.shipping.models import ShippingMethod
from lfs.tests.attacks.access.conftest import VICTIM_SECRET, Victim
from lfs.tests.attacks.access.helpers import database_snapshot

pytestmark = pytest.mark.django_db


def address_values(address: Address) -> dict:
    """The stored fields of ``address``, read fresh from the database."""
    return Address.objects.filter(pk=address.pk).values().get()


def postal_data(prefix: str, line1: str) -> dict[str, str]:
    """A complete posted address form of the type ``prefix`` (invoice or shipping) in Germany."""
    return {
        f"{prefix}-firstname": "Mallory",
        f"{prefix}-lastname": "Attacker",
        f"{prefix}-line1": line1,
        f"{prefix}-city": "Hamburg",
        f"{prefix}-code": "20095",
        f"{prefix}-country": "DE",
        f"{prefix}-email": "mallory@example.com",
        f"{prefix}-phone": "040 1234",
    }


def foreign_address_ids(victim: Victim) -> dict[str, str]:
    """Form fields an attacker adds to point a form at the victim's addresses and customer."""
    return {
        "id": str(victim.invoice_address.pk),
        "invoice-id": str(victim.invoice_address.pk),
        "shipping-id": str(victim.shipping_address.pk),
        "invoice_address": str(victim.invoice_address.pk),
        "shipping_address": str(victim.shipping_address.pk),
        "selected_invoice_address": str(victim.invoice_address.pk),
        "selected_shipping_address": str(victim.shipping_address.pk),
        "selected_invoice_address_id": str(victim.invoice_address.pk),
        "selected_shipping_address_id": str(victim.shipping_address.pk),
        "customer": str(victim.customer.pk),
        "customer_id": str(victim.customer.pk),
        "invoice-customer": str(victim.customer.pk),
    }


class TestOrders:
    def test_customer_cannot_open_the_order_page_of_another_customer(self, victim, attacker_client):
        response = attacker_client.get(reverse("lfs_my_order", args=[victim.order.pk]))

        assert response.status_code == 404
        assert VICTIM_SECRET not in response.content.decode()
        assert victim.order.number not in response.content.decode()

    def test_customer_does_not_see_the_order_of_another_customer_in_the_order_list(self, victim, attacker_client):
        response = attacker_client.get(reverse("lfs_my_orders"))

        assert response.status_code == 200
        assert list(response.context["orders"]) == []
        assert victim.order.number not in response.content.decode()

    def test_order_list_filter_post_does_not_show_the_orders_of_another_customer(self, victim, attacker_client):
        response = attacker_client.post(reverse("lfs_my_orders"), {"date-filter": "12", "user": victim.user.pk})

        assert list(response.context["orders"]) == []
        assert victim.order.number not in response.content.decode()

    def test_visitor_cannot_open_an_order_page_by_its_id(self, victim, client):
        response = client.get(reverse("lfs_my_order", args=[victim.order.pk]))

        assert response.status_code == 302
        assert response["Location"].startswith(reverse("lfs_login"))

    def test_visitor_does_not_see_another_customers_order_on_the_thank_you_page(self, victim, client):
        """The thank-you page shows the order the session placed; an id in the request must not replace it."""
        response = client.get(reverse("lfs_thank_you"), {"order": victim.order.pk, "id": victim.order.pk})

        assert response.context["order"] is None
        assert victim.order.number not in response.content.decode()


class TestCartItems:
    def test_customer_cannot_delete_a_cart_item_of_another_customer(self, victim, attacker_with_cart):
        response = attacker_with_cart.get(reverse("lfs_delete_cart_item", args=[victim.cart_item.pk]))

        assert response.status_code == 404
        assert CartItem.objects.filter(pk=victim.cart_item.pk, amount=2).exists()

    def test_customer_cannot_delete_a_cart_item_of_another_customer_by_post(self, victim, attacker_with_cart):
        response = attacker_with_cart.post(reverse("lfs_delete_cart_item", args=[victim.cart_item.pk]))

        assert response.status_code == 404
        assert CartItem.objects.filter(pk=victim.cart_item.pk, amount=2).exists()

    def test_visitor_with_a_cart_cannot_delete_a_cart_item_of_a_customer(self, victim, client, product):
        session = client.session
        session.save()
        CartItem.objects.create(cart=Cart.objects.create(session=session.session_key), product=product, amount=1)

        response = client.get(reverse("lfs_delete_cart_item", args=[victim.cart_item.pk]))

        assert response.status_code == 404
        assert CartItem.objects.filter(pk=victim.cart_item.pk, amount=2).exists()

    def test_visitor_without_a_cart_cannot_delete_a_cart_item_of_a_customer(self, victim, client):
        response = client.get(reverse("lfs_delete_cart_item", args=[victim.cart_item.pk]))

        assert response.status_code == 404
        assert CartItem.objects.filter(pk=victim.cart_item.pk, amount=2).exists()

    def test_refreshing_the_own_cart_with_the_item_id_of_another_customer_leaves_that_item(
        self, victim, attacker_with_cart
    ):
        response = attacker_with_cart.post(
            reverse("lfs_refresh_cart"),
            {
                f"amount-cart-item_{victim.cart_item.pk}": "0",
                "shipping_method": ShippingMethod.objects.create(name="Standard", active=True).pk,
                "payment_method": BY_INVOICE,
            },
        )

        assert response.status_code == 200
        assert CartItem.objects.filter(pk=victim.cart_item.pk, amount=2).exists()

    def test_customer_does_not_see_the_cart_of_another_customer(self, victim, attacker_client):
        response = attacker_client.get(reverse("lfs_cart"))

        assert response.status_code == 200
        assert f"amount-cart-item_{victim.cart_item.pk}" not in response.content.decode()
        assert victim.cart_item.product.get_absolute_url() not in response.content.decode()


class TestAddresses:
    def test_saving_my_addresses_with_ids_of_another_customer_changes_only_the_own(self, victim, attacker_client):
        victims_before = [address_values(victim.invoice_address), address_values(victim.shipping_address)]

        response = attacker_client.post(
            reverse("lfs_my_addresses"),
            {
                **postal_data("invoice", "Mallory Road 1"),
                **postal_data("shipping", "Mallory Road 2"),
                **foreign_address_ids(victim),
            },
        )

        assert response.status_code == 302
        assert [address_values(victim.invoice_address), address_values(victim.shipping_address)] == victims_before
        attackers = Customer.objects.get(user__username="mallory@example.com")
        assert attackers.selected_invoice_address.line1 == "Mallory Road 1"
        assert attackers.selected_invoice_address.pk != victim.invoice_address.pk

    def test_my_addresses_page_does_not_show_another_customers_address_by_id(self, victim, attacker_client):
        response = attacker_client.get(reverse("lfs_my_addresses"), foreign_address_ids(victim))

        assert response.status_code == 200
        assert VICTIM_SECRET not in response.content.decode()

    def test_checkout_with_posted_address_ids_of_another_customer_uses_the_own_addresses(
        self, victim, attacker_with_cart
    ):
        victims_before = [address_values(victim.invoice_address), address_values(victim.shipping_address)]

        response = attacker_with_cart.post(
            reverse("lfs_checkout_addresses"),
            {
                **postal_data("invoice", "Mallory Road 1"),
                **postal_data("shipping", "Mallory Road 2"),
                "no_shipping": "on",
                **foreign_address_ids(victim),
            },
        )

        assert response.status_code == 302
        assert [address_values(victim.invoice_address), address_values(victim.shipping_address)] == victims_before
        attackers = Customer.objects.get(user__username="mallory@example.com")
        assert {attackers.selected_invoice_address.pk, attackers.selected_shipping_address.pk}.isdisjoint(
            {victim.invoice_address.pk, victim.shipping_address.pk}
        )
        check_page = attacker_with_cart.get(reverse("lfs_checkout_check_and_pay"))
        assert VICTIM_SECRET not in check_page.content.decode()
        assert "Mallory Road 1" in check_page.content.decode()

    @pytest.mark.parametrize(
        "url_name, field",
        [
            ("lfs_changed_invoice_country", "invoice-country"),
            ("lfs_changed_shipping_country", "shipping-country"),
        ],
    )
    def test_changing_the_country_with_ids_of_another_customer_leaves_that_customers_address(
        self, victim, attacker_with_cart, url_name, field
    ):
        victims_before = [address_values(victim.invoice_address), address_values(victim.shipping_address)]

        response = attacker_with_cart.post(reverse(url_name), {field: "at", **foreign_address_ids(victim)})

        assert response.status_code == 200
        assert [address_values(victim.invoice_address), address_values(victim.shipping_address)] == victims_before
        assert VICTIM_SECRET not in response.content.decode()

    def test_refreshing_the_cart_with_a_country_leaves_another_customers_addresses(self, victim, attacker_with_cart):
        victims_before = [address_values(victim.invoice_address), address_values(victim.shipping_address)]

        attacker_with_cart.post(
            reverse("lfs_refresh_cart"),
            {
                "country": "at",
                "shipping_method": ShippingMethod.objects.create(name="Standard", active=True).pk,
                "payment_method": BY_INVOICE,
                **foreign_address_ids(victim),
            },
        )

        assert [address_values(victim.invoice_address), address_values(victim.shipping_address)] == victims_before


class TestAccount:
    def test_changing_the_email_with_the_id_of_another_customer_changes_only_the_own(self, victim, attacker_client):
        response = attacker_client.post(
            reverse("lfs_my_email"), {"email": "new@example.com", "id": victim.user.pk, "user": victim.user.pk}
        )

        assert response.status_code == 302
        victim.user.refresh_from_db()
        assert victim.user.email == "victim@example.com"
        assert User.objects.get(email="new@example.com").pk != victim.user.pk

    def test_changing_the_password_with_the_id_of_another_customer_changes_only_the_own(self, victim, attacker_client):
        response = attacker_client.post(
            reverse("lfs_my_password"),
            {
                "old_password": "mallory-pw",
                "new_password1": "Very-new-passw0rd!",
                "new_password2": "Very-new-passw0rd!",
                "id": victim.user.pk,
                "user": victim.user.pk,
            },
        )

        assert response.status_code == 302
        assert Client().login(username="victim@example.com", password="victim-pw")
        assert not Client().login(username="victim@example.com", password="Very-new-passw0rd!")


ACCOUNT_PAGES = ["lfs_my_account", "lfs_my_addresses", "lfs_my_email", "lfs_my_orders", "lfs_my_password"]


class TestAccountPagesWithoutLogin:
    @pytest.mark.parametrize("url_name", ACCOUNT_PAGES)
    def test_visitor_opening_an_account_page_is_sent_to_the_login(self, victim, client, url_name):
        response = client.get(reverse(url_name))

        assert response.status_code == 302
        assert response["Location"].startswith(reverse("lfs_login"))

    @pytest.mark.parametrize("url_name", ACCOUNT_PAGES)
    def test_visitor_posting_to_an_account_page_changes_nothing(self, victim, client, url_name):
        before = database_snapshot()

        response = client.post(
            reverse(url_name),
            {
                "email": "new@example.com",
                "old_password": "victim-pw",
                "new_password1": "Very-new-passw0rd!",
                "new_password2": "Very-new-passw0rd!",
                **postal_data("invoice", "Mallory Road 1"),
                **postal_data("shipping", "Mallory Road 2"),
                **foreign_address_ids(victim),
                "user": victim.user.pk,
            },
        )

        assert response.status_code == 302
        assert response["Location"].startswith(reverse("lfs_login"))
        assert database_snapshot() == before

    def test_visitor_posting_to_an_order_page_by_id_changes_nothing(self, victim, client):
        before = database_snapshot()

        response = client.post(reverse("lfs_my_order", args=[victim.order.pk]), {"state": "5"})

        assert response.status_code == 302
        assert response["Location"].startswith(reverse("lfs_login"))
        assert database_snapshot() == before
        assert Order.objects.get(pk=victim.order.pk).state == victim.order.state
