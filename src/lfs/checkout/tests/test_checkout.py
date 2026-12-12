"""The checkout through real requests: where the dispatcher sends a customer, logging in or registering on the way,
the three steps (addresses, payment and shipping, check and pay), vouchers, the thank you
page, and the ajax requests that update the customer while they fill in the forms."""

import json
import re

import pytest
from django.contrib.auth.models import User
from django.core import mail
from django.test import Client
from django.contrib.messages import get_messages
from django.urls import reverse

from lfs.addresses.models import Address
from lfs.cart.models import Cart
from lfs.checkout.settings import CHECKOUT_TYPE_ANON, CHECKOUT_TYPE_AUTH
from lfs.core.models import Country
from lfs.criteria.models import CountryCriterion, Criterion
from lfs.customer.forms import sign_form_start
from lfs.customer.models import Customer
from lfs.discounts.models import Discount
from lfs.discounts.settings import DISCOUNT_TYPE_ABSOLUTE
from lfs.order.models import Order
from lfs.payment.models import PaymentMethod
from lfs.payment.settings import BY_INVOICE, CASH_ON_DELIVERY
from lfs.shipping.models import ShippingMethod
from lfs.voucher.models import Voucher
from lfs.voucher.settings import ABSOLUTE

import datetime
import time

pytestmark = pytest.mark.django_db

TODAY = datetime.date.today()


def set_checkout_type(shop, checkout_type: int) -> None:
    shop.checkout_type = checkout_type
    shop.save()


def address_data(prefix: str, country: str = "DE", **fields) -> dict[str, str]:
    """POST data of the invoice or shipping address form, as the checkout pages send it."""
    values = {
        "firstname": "Bob",
        "lastname": "Builder",
        "line1": "Main Street 1",
        "city": "Hamburg",
        "code": "20095",
        "country": country,
        "email": "bob@example.com",
        "phone": "040 1234",
    }
    values.update(fields)
    return {f"{prefix}-{key}": value for key, value in values.items()}


def assert_sent_to_the_empty_cart(response) -> None:
    """The response (followed) redirected to the cart, which says it is empty."""
    assert response.redirect_chain[-1] == (reverse("lfs_cart"), 302)
    assert "Your Cart is empty" in response.content.decode()


def json_of(response) -> dict:
    return json.loads(response.content)


class TestDispatcher:
    url = reverse("lfs_checkout_dispatcher")

    def test_without_a_cart_sends_the_customer_to_the_empty_cart(self, client, shop):
        assert_sent_to_the_empty_cart(client.get(self.url, follow=True))

    def test_a_cart_without_items_sends_the_customer_to_the_empty_cart(self, client, shop):
        Cart.objects.create(session=client.session.session_key)

        assert_sent_to_the_empty_cart(client.get(self.url, follow=True))

    def test_a_visitor_is_asked_to_log_in_first(self, visitor_client, shop):
        assert visitor_client.get(self.url)["Location"] == reverse("lfs_checkout_login")

    def test_a_visitor_goes_straight_to_the_addresses_in_a_shop_for_anonymous_checkout(self, visitor_client, shop):
        set_checkout_type(shop, CHECKOUT_TYPE_ANON)

        assert visitor_client.get(self.url)["Location"] == reverse("lfs_checkout_addresses")

    def test_a_logged_in_customer_goes_straight_to_the_addresses(self, customer_client):
        assert customer_client.get(self.url)["Location"] == reverse("lfs_checkout_addresses")

    def test_keeps_the_cart_for_the_begin_checkout_tracking(self, customer_client):
        customer_client.get(self.url)

        tracking = customer_client.session["begin_checkout_tracking"]
        assert [(i["name"], i["quantity"]) for i in tracking["line_items"]] == [("Spade", 1)]
        assert tracking["currency"] == "EUR"


class TestLogin:
    url = reverse("lfs_checkout_login")

    def test_a_logged_in_customer_is_sent_on_to_the_addresses(self, customer_client):
        assert customer_client.get(self.url)["Location"] == reverse("lfs_checkout_addresses")

    def test_a_shop_for_anonymous_checkout_skips_the_login(self, client, shop):
        set_checkout_type(shop, CHECKOUT_TYPE_ANON)

        assert client.get(self.url)["Location"] == reverse("lfs_checkout_addresses")


def test_the_old_checkout_url_leads_into_the_checkout_in_steps(customer_client):
    """Old links and bookmarks to /checkout/ (e.g. "back to the checkout" of lfs-paypal) must not end in the removed
    one page checkout."""
    assert customer_client.get(reverse("lfs_checkout"))["Location"] == reverse("lfs_checkout_dispatcher")

    def test_offers_anonymous_checkout_unless_the_shop_requires_an_account(self, client, shop):
        assert client.get(self.url).context["anonymous_checkout"] is True

        set_checkout_type(shop, CHECKOUT_TYPE_AUTH)

        assert client.get(self.url).context["anonymous_checkout"] is False

    def test_logging_in_keeps_the_visitors_cart_and_goes_on_to_the_addresses(self, visitor_client):
        user = User.objects.create_user(username="joe@example.com", email="joe@example.com", password="secret")

        response = visitor_client.post(
            self.url, {"action": "login", "username": "joe@example.com", "password": "secret"}
        )

        assert response["Location"] == reverse("lfs_checkout_addresses")
        assert int(visitor_client.session["_auth_user_id"]) == user.pk
        assert [i.product.name for i in Cart.objects.get(user=user).get_items()] == ["Spade"]

    def test_a_wrong_password_logs_nobody_in(self, visitor_client):
        User.objects.create_user(username="joe@example.com", email="joe@example.com", password="secret")

        response = visitor_client.post(self.url, {"action": "login", "username": "joe@example.com", "password": "no"})

        assert response.status_code == 200
        assert response.context["login_form"].errors
        assert "_auth_user_id" not in visitor_client.session

    def test_registering_creates_the_account_logs_in_and_keeps_the_cart(self, visitor_client):
        response = visitor_client.post(
            self.url,
            {
                "action": "register",
                "email": "new@example.com",
                "password_1": "secret",
                "password_2": "secret",
                "started": sign_form_start(time.time() - 10),
            },
        )

        user = User.objects.get(email="new@example.com")
        assert response["Location"] == reverse("lfs_checkout_addresses")
        assert int(visitor_client.session["_auth_user_id"]) == user.pk
        assert [i.product.name for i in Cart.objects.get(user=user).get_items()] == ["Spade"]


class TestAddresses:
    url = reverse("lfs_checkout_addresses")

    @pytest.mark.parametrize("method", ["get", "post"])
    def test_without_a_cart_sends_the_customer_to_the_empty_cart(self, customer_client, customer, method):
        Cart.objects.all().delete()

        response = getattr(customer_client, method)(self.url, address_data("invoice", city="Hamburg"), follow=True)

        assert_sent_to_the_empty_cart(response)
        assert Customer.objects.get(pk=customer.pk).selected_invoice_address.city == "Berlin"

    @pytest.mark.parametrize("method", ["get", "post"])
    def test_an_empty_cart_sends_the_customer_to_the_empty_cart(self, customer_client, customer, method):
        item = Cart.objects.get(user=customer.user).get_items().get()
        customer_client.post(reverse("lfs_delete_cart_item", args=[item.pk]))

        response = getattr(customer_client, method)(self.url, address_data("invoice", city="Hamburg"), follow=True)

        assert_sent_to_the_empty_cart(response)
        assert Customer.objects.get(pk=customer.pk).selected_invoice_address.city == "Berlin"

    def test_a_visitor_must_log_in_when_the_shop_requires_an_account(self, visitor_client, shop):
        set_checkout_type(shop, CHECKOUT_TYPE_AUTH)

        assert visitor_client.get(self.url)["Location"] == reverse("lfs_checkout_login")
        assert visitor_client.post(self.url, address_data("invoice"))["Location"] == reverse("lfs_checkout_login")

    def test_the_invoice_address_is_also_the_shipping_address(self, customer_client, customer):
        response = customer_client.post(self.url, address_data("invoice", city="Hamburg"))

        customer = Customer.objects.get(pk=customer.pk)
        invoice, shipping = customer.selected_invoice_address, customer.selected_shipping_address
        assert response["Location"] == reverse("lfs_checkout_payment_and_shipping")
        assert (invoice.firstname, invoice.city, invoice.zip_code, invoice.email) == (
            "Bob",
            "Hamburg",
            "20095",
            "bob@example.com",
        )
        assert shipping.pk != invoice.pk
        assert (shipping.firstname, shipping.city) == ("Bob", "Hamburg")

    def test_a_different_shipping_address_is_kept(self, customer_client, customer):
        data = address_data("invoice") | address_data("shipping", firstname="Alice", city="Munich", code="80331")

        customer_client.post(self.url, data | {"no_shipping": "on"})

        customer = Customer.objects.get(pk=customer.pk)
        assert customer.selected_invoice_address.city == "Hamburg"
        shipping = customer.selected_shipping_address
        assert (shipping.firstname, shipping.city, shipping.zip_code) == ("Alice", "Munich", "80331")

    def test_shows_the_address_forms_of_the_customers_countries(self, customer_client, customer):
        customer.selected_invoice_address.country = Country.objects.get(code="us")
        customer.selected_invoice_address.save()
        customer.selected_shipping_address.country = Country.objects.get(code="ie")
        customer.selected_shipping_address.save()

        response = customer_client.get(self.url)

        assert "Washington" in response.context["invoice_address_inline"]  # a US state
        assert "Offaly" in response.context["shipping_address_inline"]  # an Irish county

    @pytest.mark.parametrize(
        "country, postal",
        [
            ("DE", {"code": "20095"}),
            ("NL", {"code": "1012 PL"}),  # no state
            ("IE", {"state": "carlow"}),  # no postal code
        ],
    )
    def test_places_the_order_in_countries_with_different_address_forms(self, customer_client, country, postal):
        data = address_data("invoice", country, phone="111", email="a@example.com", **postal)

        customer_client.post(self.url, data)
        response = customer_client.post(reverse("lfs_checkout_check_and_pay"))

        assert response["Location"] == reverse("lfs_thank_you")
        invoice = Order.objects.get().invoice_address
        assert (invoice.country.code, invoice.phone, invoice.email) == (country.lower(), "111", "a@example.com")

    def test_a_shop_that_does_not_require_the_phone_number_accepts_an_address_without_one(
        self, customer_client, customer, settings
    ):
        settings.LFS_INVOICE_PHONE_REQUIRED = False

        response = customer_client.post(self.url, address_data("invoice", firstname="Alice", phone=""))

        assert response["Location"] == reverse("lfs_checkout_payment_and_shipping")
        invoice = Customer.objects.get(pk=customer.pk).selected_invoice_address
        assert (invoice.firstname, invoice.phone) == ("Alice", None)

    def test_a_shop_that_requires_the_shipping_phone_number_refuses_a_shipping_address_without_one(
        self, customer_client, customer, settings
    ):
        settings.LFS_SHIPPING_PHONE_REQUIRED = True
        data = address_data("invoice") | address_data("shipping", firstname="Alice", phone="")

        response = customer_client.post(self.url, data | {"no_shipping": "on"})

        assert response.status_code == 200
        assert Customer.objects.get(pk=customer.pk).selected_shipping_address.firstname != "Alice"

    def test_an_incomplete_address_stays_on_the_page_and_saves_nothing(self, customer_client, customer):
        response = customer_client.post(self.url, address_data("invoice", lastname=""))

        customer = Customer.objects.get(pk=customer.pk)
        assert response.status_code == 200
        assert customer.selected_invoice_address.lastname == "Doe"

    def test_shows_the_begin_checkout_tracking_once(self, customer_client):
        customer_client.get(reverse("lfs_checkout_dispatcher"))

        response = customer_client.get(self.url)

        assert [i["name"] for i in response.context["begin_checkout_tracking"]["line_items"]] == ["Spade"]
        assert "begin_checkout_tracking" not in customer_client.session

    def test_coming_back_to_the_addresses_does_not_track_the_begin_of_the_checkout_again(self, customer_client):
        """Reloading the page or the back links from the later steps used to count another begin_checkout."""
        customer_client.get(reverse("lfs_checkout_dispatcher"))
        customer_client.get(self.url)

        response = customer_client.get(self.url)

        assert response.context["begin_checkout_tracking"] is None

    def test_an_incomplete_address_does_not_track_the_begin_of_the_checkout_again(self, customer_client):
        response = customer_client.post(self.url, address_data("invoice", lastname=""))

        assert response.context["begin_checkout_tracking"] is None


class TestPaymentAndShipping:
    url = reverse("lfs_checkout_payment_and_shipping")

    def test_lists_the_shipping_and_payment_methods(self, customer_client):
        response = customer_client.get(self.url)

        assert "Standard" in response.context["shipping_inline"]
        assert "By invoice" in response.context["payment_inline"]

    def test_preselects_methods_valid_for_a_country_changed_in_the_addresses(self, customer_client, customer, tax):
        """The cart no longer offers country, shipping and payment, so the addresses are where the country changes."""
        germany = Country.objects.get(code="de")
        CountryCriterion.objects.create(
            content=customer.selected_shipping_method, operator=Criterion.IS_SELECTED
        ).value.add(germany)
        CountryCriterion.objects.create(
            content=customer.selected_payment_method, operator=Criterion.IS_SELECTED
        ).value.add(germany)
        international = ShippingMethod.objects.create(name="International", active=True, price=15, tax=tax, priority=2)
        customer_client.post(
            reverse("lfs_checkout_addresses"), address_data("invoice", country="AT", code="1010", city="Wien")
        )

        response = customer_client.get(self.url)

        customer.refresh_from_db()
        assert customer.selected_shipping_address.country.code == "at"
        assert customer.selected_shipping_method == international
        assert customer.selected_payment_method != PaymentMethod.objects.get(pk=BY_INVOICE)
        assert re.search(rf'checked="checked"\s+value="{international.pk}"', response.context["shipping_inline"])

    def test_goes_on_to_check_and_pay(self, customer_client):
        assert customer_client.post(self.url)["Location"] == reverse("lfs_checkout_check_and_pay")

    def test_check_and_pay_tracks_the_chosen_shipping_and_payment_once(self, customer_client):
        """Feeds add_shipping_info / add_payment_info; reloading check-and-pay must not count them again."""
        customer_client.post(self.url)

        first = customer_client.get(reverse("lfs_checkout_check_and_pay")).context["shipping_payment_tracking"]
        second = customer_client.get(reverse("lfs_checkout_check_and_pay")).context["shipping_payment_tracking"]

        assert (first["shipping_method"], first["payment_method"]) == ("Standard", "By invoice")
        assert [(i["name"], i["quantity"]) for i in first["line_items"]] == [("Spade", 1)]
        assert first["currency"] == "EUR"
        assert second is None

    def test_check_and_pay_tracks_nothing_without_the_payment_and_shipping_step(self, customer_client):
        response = customer_client.get(reverse("lfs_checkout_check_and_pay"))

        assert response.context["shipping_payment_tracking"] is None


class TestCheckAndPay:
    url = reverse("lfs_checkout_check_and_pay")

    def test_shows_the_customers_addresses_and_methods(self, customer_client, customer):
        response = customer_client.get(self.url)

        assert response.context["invoice_address"] == customer.selected_invoice_address
        assert response.context["shipping_address"] == customer.selected_shipping_address
        assert response.context["shipping_method"].name == "Standard"
        assert response.context["payment_method"].pk == BY_INVOICE

    def test_places_the_order_with_copies_of_the_addresses_and_empties_the_cart(self, customer_client, customer):
        response = customer_client.post(self.url, {"message": "Ring twice"})

        order = Order.objects.get()
        assert response["Location"] == reverse("lfs_thank_you")
        assert (order.user, order.price, order.message) == (customer.user, 101.0, "Ring twice")
        assert [i.product_name for i in order.items.all()] == ["Spade"]
        assert order.invoice_address.pk != customer.selected_invoice_address.pk
        assert (order.invoice_address.firstname, order.shipping_address.firstname) == ("John", "Jane")
        assert not Cart.objects.filter(user=customer.user).exists()
        assert [m.to for m in mail.outbox] == [["joe@example.com"]]


class TestStepsWithoutItems:
    """Payment and shipping, and check and pay, opened when the cart is gone or empty (e.g. emptied in another tab)
    send the customer to the empty cart instead of showing the step, and never place an order."""

    steps = ["lfs_checkout_payment_and_shipping", "lfs_checkout_check_and_pay"]

    @pytest.mark.parametrize("step", steps)
    @pytest.mark.parametrize("method", ["get", "post"])
    def test_an_empty_cart_sends_the_customer_to_the_empty_cart(self, customer_client, customer, step, method):
        item = Cart.objects.get(user=customer.user).get_items().get()
        customer_client.post(reverse("lfs_delete_cart_item", args=[item.pk]))

        response = getattr(customer_client, method)(reverse(step), {"confirm_toc": "on"}, follow=True)

        assert_sent_to_the_empty_cart(response)
        assert Order.objects.count() == 0
        assert mail.outbox == []

    @pytest.mark.parametrize("method", ["get", "post"])
    def test_payment_and_shipping_without_a_cart_sends_the_customer_to_the_empty_cart(self, customer_client, method):
        Cart.objects.all().delete()

        response = getattr(customer_client, method)(reverse("lfs_checkout_payment_and_shipping"), follow=True)

        assert_sent_to_the_empty_cart(response)

    def test_buying_with_an_empty_cart_says_that_no_order_has_been_placed(self, customer_client, customer):
        item = Cart.objects.get(user=customer.user).get_items().get()
        customer_client.post(reverse("lfs_delete_cart_item", args=[item.pk]))

        response = customer_client.post(reverse("lfs_checkout_check_and_pay"), {"confirm_toc": "on"})

        assert response["Location"] == reverse("lfs_cart")
        assert [str(m) for m in get_messages(response.wsgi_request)] == [
            "Your cart is empty, no order has been placed."
        ]

    def test_buying_without_ever_having_had_a_cart_says_that_no_order_has_been_placed(self, client, shop):
        """Only a form sent again after an order (its id in the session) may go on without a cart."""
        response = client.post(reverse("lfs_checkout_check_and_pay"), {"confirm_toc": "on"})

        assert response["Location"] == reverse("lfs_cart")
        assert [str(m) for m in get_messages(response.wsgi_request)] == [
            "Your cart is empty, no order has been placed."
        ]
        assert not Customer.objects.exists()

    def test_check_and_pay_without_a_cart_sends_the_customer_to_the_empty_cart(self, customer_client):
        Cart.objects.all().delete()

        response = customer_client.get(reverse("lfs_checkout_check_and_pay"), follow=True)

        assert_sent_to_the_empty_cart(response)


class TestVouchers:
    @pytest.fixture
    def voucher(self, shop):
        return Voucher.objects.create(
            number="TEN", kind_of=ABSOLUTE, value=10, start_date=TODAY, end_date=TODAY, active=True
        )

    def test_a_valid_voucher_lowers_the_price_of_the_order(self, customer_client, voucher):
        response = customer_client.post(reverse("lfs_set_voucher"), {"voucher": "TEN"})
        customer_client.post(reverse("lfs_checkout_check_and_pay"))

        order = Order.objects.get()
        assert json_of(response)["is_valid_voucher"] is True
        assert (order.voucher_number, order.voucher_price, order.price) == ("TEN", 10.0, 91.0)
        voucher.refresh_from_db()
        assert voucher.used_amount == 1

    def test_a_voucher_that_does_not_sum_up_is_left_out_when_the_summing_discounts_give_more(
        self, customer_client, voucher
    ):
        for name, value in (("Summer", 5), ("Loyalty", 3)):
            Discount.objects.create(name=name, active=True, value=value, type=DISCOUNT_TYPE_ABSOLUTE, sums_up=True)
        Voucher.objects.filter(pk=voucher.pk).update(value=3, sums_up=False)
        customer_client.post(reverse("lfs_set_voucher"), {"voucher": "TEN"})

        page = customer_client.get(reverse("lfs_checkout_check_and_pay")).content.decode()
        customer_client.post(reverse("lfs_checkout_check_and_pay"))

        assert 'id="voucher-display"' not in page
        order = Order.objects.get()
        # 100 for the product and 1 for shipping, less 5 + 3; not less the voucher's 3 on top
        assert (order.price, order.voucher_number, order.voucher_price) == (93.0, "", 0.0)
        assert sorted(order.items.filter(price_gross__lt=0).values_list("product_name", flat=True)) == [
            "Loyalty",
            "Summer",
        ]
        voucher.refresh_from_db()
        assert voucher.used_amount == 0

    def test_an_unknown_voucher_is_refused(self, customer_client, voucher):
        response = customer_client.post(reverse("lfs_set_voucher"), {"voucher": "NONE"})
        customer_client.post(reverse("lfs_checkout_check_and_pay"))

        assert json_of(response)["is_valid_voucher"] is False
        assert "voucher" not in customer_client.session
        assert Order.objects.get().price == 101.0

    @pytest.mark.parametrize(
        "language, unknown, valid",
        [
            ("en", "The voucher doesn't exist.", "The voucher is valid."),
            ("de", "Dieser Gutschein existiert nicht", "Der Gutschein ist gültig."),
        ],
    )
    def test_the_voucher_messages_are_in_the_shops_language(
        self, customer_client, voucher, settings, language, unknown, valid
    ):
        """They used to be German in every shop."""
        settings.LANGUAGE_CODE = language

        refused = customer_client.post(reverse("lfs_set_voucher"), {"voucher": "NONE"})
        accepted = customer_client.post(reverse("lfs_set_voucher"), {"voucher": "TEN"})

        assert (json_of(refused)["message"], json_of(accepted)["message"]) == (unknown, valid)

    def refuse(self, client, times: int) -> list[str]:
        """Enter ``times`` refused numbers, alternately unknown and of an inactive voucher; return the messages."""
        Voucher.objects.get_or_create(
            number="OFF", defaults={"kind_of": ABSOLUTE, "start_date": TODAY, "end_date": TODAY, "active": False}
        )
        numbers = [f"GUESS{i}" if i % 2 else "OFF" for i in range(times)]
        return [json_of(client.post(reverse("lfs_set_voucher"), {"voucher": n}))["message"] for n in numbers]

    def test_after_ten_refused_numbers_even_a_valid_voucher_is_refused(self, customer_client, voucher):
        """Guessing voucher numbers: a session gets ten tries an hour."""
        assert "Too many" not in " ".join(self.refuse(customer_client, 10))

        response = customer_client.post(reverse("lfs_set_voucher"), {"voucher": "TEN"})
        customer_client.post(reverse("lfs_checkout_check_and_pay"))

        assert json_of(response)["is_valid_voucher"] is False
        assert json_of(response)["message"] == (
            "Too many invalid voucher numbers have been entered. Please try again later."
        )
        assert Order.objects.get().price == 101.0

    def test_after_nine_refused_numbers_a_valid_voucher_is_accepted(self, customer_client, voucher):
        self.refuse(customer_client, 9)

        response = customer_client.post(reverse("lfs_set_voucher"), {"voucher": "TEN"})

        assert json_of(response)["is_valid_voucher"] is True

    def test_refused_numbers_older_than_an_hour_no_longer_count(self, customer_client, voucher, mocker):
        """Starts at 23:30, so the hour later is already the next day; the voucher is valid then too."""
        voucher.end_date = TODAY + datetime.timedelta(days=1)
        voucher.save()
        late_evening = datetime.datetime.combine(TODAY, datetime.time(23, 30)).timestamp()
        mocker.patch("time.time", return_value=late_evening)
        self.refuse(customer_client, 10)
        mocker.patch("time.time", return_value=late_evening + 3601)

        response = customer_client.post(reverse("lfs_set_voucher"), {"voucher": "TEN"})

        assert json_of(response)["is_valid_voucher"] is True

    def test_refused_numbers_count_per_session(self, customer_client, voucher, product):
        """Another customer is not locked out by someone guessing."""
        self.refuse(customer_client, 10)
        other = Client()
        other.post(reverse("lfs_add_to_cart"), {"action": "add-to-cart", "product_id": product.pk})

        assert json_of(other.post(reverse("lfs_set_voucher"), {"voucher": "TEN"}))["is_valid_voucher"] is True

    def test_a_removed_voucher_no_longer_counts(self, customer_client, voucher):
        customer_client.post(reverse("lfs_set_voucher"), {"voucher": "TEN"})

        customer_client.post(reverse("lfs_delete_voucher"))
        customer_client.post(reverse("lfs_checkout_check_and_pay"))

        assert Order.objects.get().price == 101.0


class TestThankYou:
    def test_shows_the_order_once_and_forgets_the_voucher(self, customer_client):
        customer_client.post(reverse("lfs_checkout_check_and_pay"))
        session = customer_client.session
        session["voucher"] = "TEN"
        session.save()

        first = customer_client.get(reverse("lfs_thank_you"))
        second = customer_client.get(reverse("lfs_thank_you"))

        assert first.context["order"] == Order.objects.get()
        assert first.context["order_tracking"]["value"] == Order.objects.get().price
        assert second.context["order"] is None
        assert "voucher" not in customer_client.session


class TestUpdatesWhileFillingIn:
    def test_changing_the_invoice_country_changes_the_selected_address(self, customer_client, customer):
        addresses = Address.objects.count()

        response = customer_client.post(reverse("lfs_changed_invoice_country"), {"invoice-country": "ie"})

        customer = Customer.objects.get(pk=customer.pk)
        assert customer.selected_invoice_address.country.code == "ie"
        assert Address.objects.count() == addresses
        assert "Offaly" in json_of(response)["invoice_address"]

    def test_changing_the_shipping_country_changes_the_selected_address(self, customer_client, customer):
        addresses = Address.objects.count()

        response = customer_client.post(reverse("lfs_changed_shipping_country"), {"shipping-country": "ie"})

        customer = Customer.objects.get(pk=customer.pk)
        assert customer.selected_shipping_address.country.code == "ie"
        assert Address.objects.count() == addresses
        assert "Offaly" in json_of(response)["shipping_address"]

    def test_the_chosen_shipping_and_payment_methods_are_kept(self, customer_client, customer, tax):
        express = ShippingMethod.objects.create(name="Express", active=True, price=10, tax=tax)

        response = customer_client.post(
            reverse("lfs_changed_checkout"),
            {"shipping-method": express.pk, "payment_method": CASH_ON_DELIVERY, "shipping-country": "de"},
        )

        customer = Customer.objects.get(pk=customer.pk)
        assert (customer.selected_shipping_method, customer.selected_payment_method_id) == (express, CASH_ON_DELIVERY)
        assert set(json_of(response)) == {"shipping", "payment", "cart"}

    def test_a_method_that_cannot_be_used_is_replaced_by_a_valid_one(self, customer_client, customer):
        PaymentMethod.objects.filter(pk=CASH_ON_DELIVERY).update(active=False)

        customer_client.post(reverse("lfs_changed_checkout"), {"payment_method": CASH_ON_DELIVERY})

        customer = Customer.objects.get(pk=customer.pk)
        assert customer.selected_payment_method_id != CASH_ON_DELIVERY
        assert customer.selected_payment_method.active

    def test_a_country_chosen_in_the_cart_carries_into_the_checkout(self, customer_client, customer):
        item = Cart.objects.get(user=customer.user).get_items()[0]

        # The cart form always sends the chosen shipping and payment method along.
        response = customer_client.post(
            reverse("lfs_refresh_cart"),
            {
                "country": "at",
                f"amount-cart-item_{item.id}": 1,
                "shipping_method": customer.selected_shipping_method.pk,
                "payment_method": customer.selected_payment_method.pk,
            },
        )

        customer = Customer.objects.get(pk=customer.pk)
        assert response.status_code == 200
        assert customer.selected_shipping_address.country.code == "at"
        assert customer.selected_invoice_address.country.code == "at"
