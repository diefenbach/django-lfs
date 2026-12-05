"""Attacks on the checkout through its real steps (addresses, payment and shipping, check and pay) and the cart form
that also chooses the methods: shipping and payment methods that are inactive or not valid for the customer's
country, forged prices in the order form, and placing an order without terms, without addresses, without the login
the shop asks for, or with someone else's address. Each test asserts the order that is (or is not) placed."""

import pytest
from django.contrib.auth.models import User
from django.test import Client
from django.urls import reverse

from lfs.addresses.models import Address
from lfs.cart.models import Cart, CartItem
from lfs.catalog.models import Product
from lfs.checkout.settings import CHECKOUT_TYPE_AUTH
from lfs.core.models import Country, Shop
from lfs.criteria.models import CountryCriterion, Criterion
from lfs.customer.models import Customer
from lfs.order.models import Order
from lfs.payment.models import PaymentMethod
from lfs.payment.settings import BY_INVOICE, CASH_ON_DELIVERY, PRE_PAYMENT
from lfs.shipping.models import ShippingMethod
from lfs.tax.models import Tax

pytestmark = [pytest.mark.django_db]

TODO = "see todo 2026-12-05 attack tests"


def place_order(client: Client, **data: str) -> object:
    """Send the last checkout step, check and pay, as its form does."""
    return client.post(reverse("lfs_checkout_check_and_pay"), data)


def address_data(prefix: str, country: str = "DE", **fields: str) -> dict[str, str]:
    """POST data of the invoice or shipping address form, as the checkout's addresses step sends it."""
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


def only_for(method: ShippingMethod | PaymentMethod, country: str) -> None:
    """Make the method valid only for shipping to the country with the given ISO code."""
    criterion = CountryCriterion.objects.create(content=method, operator=Criterion.IS_SELECTED)
    criterion.value.add(Country.objects.get(code=country))


def the_customer(customer: Customer) -> Customer:
    return Customer.objects.get(pk=customer.pk)


@pytest.fixture
def express(shop: Shop, tax: Tax) -> ShippingMethod:
    """A second, dearer shipping method valid everywhere."""
    return ShippingMethod.objects.create(name="Express", active=True, price=20, tax=tax, priority=20)


class TestInactiveMethods:
    def test_an_attacker_choosing_an_inactive_shipping_method_in_the_cart_does_not_get_it(
        self, customer_client, customer, express
    ):
        cheap = ShippingMethod.objects.create(name="Free", active=False, price=0, priority=1)
        item = Cart.objects.get(user=customer.user).get_items()[0]

        customer_client.post(
            reverse("lfs_refresh_cart"),
            {f"amount-cart-item_{item.pk}": 1, "shipping_method": cheap.pk, "payment_method": BY_INVOICE},
        )
        place_order(customer_client)

        order = Order.objects.get()
        assert order.shipping_method != cheap
        assert order.price == pytest.approx(101)

    @pytest.mark.xfail(
        strict=True,
        reason=f"refresh_cart stores any payment method from POST without checking it is active and valid, {TODO}",
    )
    def test_an_attacker_choosing_an_inactive_payment_method_in_the_cart_does_not_get_it(
        self, customer_client, customer
    ):
        PaymentMethod.objects.filter(pk=CASH_ON_DELIVERY).update(active=False)
        item = Cart.objects.get(user=customer.user).get_items()[0]

        customer_client.post(
            reverse("lfs_refresh_cart"),
            {
                f"amount-cart-item_{item.pk}": 1,
                "shipping_method": customer.selected_shipping_method.pk,
                "payment_method": CASH_ON_DELIVERY,
            },
        )
        place_order(customer_client)

        assert Order.objects.get().payment_method_id != CASH_ON_DELIVERY

    def test_an_attacker_choosing_an_inactive_method_in_the_checkout_does_not_get_it(self, customer_client, customer):
        cheap = ShippingMethod.objects.create(name="Free", active=False, price=0, priority=1)
        PaymentMethod.objects.filter(pk=CASH_ON_DELIVERY).update(active=False)

        customer_client.post(
            reverse("lfs_changed_checkout"), {"shipping-method": cheap.pk, "payment_method": CASH_ON_DELIVERY}
        )
        customer_client.post(
            reverse("lfs_checkout_payment_and_shipping"),
            {"shipping_method": cheap.pk, "shipping-method": cheap.pk, "payment_method": CASH_ON_DELIVERY},
        )
        place_order(customer_client, shipping_method=str(cheap.pk), payment_method=str(CASH_ON_DELIVERY))

        order = Order.objects.get()
        assert (order.shipping_method.active, order.payment_method.active) == (True, True)
        assert order.price == pytest.approx(101)

    def test_an_attacker_sending_unknown_method_ids_to_the_cart_changes_nothing(self, customer_client, customer):
        item = Cart.objects.get(user=customer.user).get_items()[0]

        response = customer_client.post(
            reverse("lfs_refresh_cart"),
            {f"amount-cart-item_{item.pk}": 1, "shipping_method": 99999, "payment_method": 99999},
        )

        assert response.status_code == 404
        customer = the_customer(customer)
        assert (customer.selected_shipping_method.name, customer.selected_payment_method_id) == ("Standard", BY_INVOICE)


class TestMethodsNotValidForTheCountry:
    """A cheap shipping method (and payment by invoice) only for Germany; the customer ships to the USA."""

    @pytest.fixture
    def domestic(self, shop: Shop, tax: Tax) -> ShippingMethod:
        method = ShippingMethod.objects.create(name="Domestic", active=True, price=0, tax=tax, priority=1)
        only_for(method, "de")
        return method

    def test_an_attacker_in_the_usa_choosing_domestic_shipping_in_the_cart_does_not_get_it(
        self, customer_client, customer, domestic
    ):
        Address.objects.filter(pk=customer.selected_shipping_address.pk).update(country=Country.objects.get(code="us"))
        item = Cart.objects.get(user=customer.user).get_items()[0]

        customer_client.post(
            reverse("lfs_refresh_cart"),
            {f"amount-cart-item_{item.pk}": 1, "shipping_method": domestic.pk, "payment_method": BY_INVOICE},
        )
        place_order(customer_client)

        assert Order.objects.get().shipping_method != domestic

    def test_an_attacker_in_the_usa_choosing_domestic_shipping_in_the_checkout_does_not_get_it(
        self, customer_client, customer, domestic
    ):
        Address.objects.filter(pk=customer.selected_shipping_address.pk).update(country=Country.objects.get(code="us"))

        customer_client.post(reverse("lfs_changed_checkout"), {"shipping-method": domestic.pk})
        place_order(customer_client)

        assert Order.objects.get().shipping_method != domestic

    @pytest.mark.xfail(
        strict=True,
        reason=f"the addresses step keeps a shipping method that is not valid for the new country, {TODO}",
    )
    def test_an_attacker_choosing_domestic_shipping_and_then_a_foreign_address_does_not_get_it(
        self, customer_client, customer, domestic
    ):
        customer_client.post(reverse("lfs_changed_checkout"), {"shipping-method": domestic.pk})
        assert the_customer(customer).selected_shipping_method == domestic  # valid while shipping to Germany

        customer_client.post(
            reverse("lfs_checkout_addresses"),
            {**address_data("invoice", "US", code="10001", state="NY"), "no_shipping": ""},
        )
        customer_client.post(reverse("lfs_checkout_payment_and_shipping"))
        place_order(customer_client)

        order = Order.objects.get()
        assert order.shipping_address.country.code == "us"
        assert order.shipping_method != domestic

    @pytest.mark.xfail(
        strict=True,
        reason=f"the addresses step keeps a payment method that is not valid for the new country, {TODO}",
    )
    def test_an_attacker_choosing_payment_by_invoice_and_then_a_foreign_address_does_not_get_it(
        self, customer_client, customer
    ):
        only_for(PaymentMethod.objects.get(pk=BY_INVOICE), "de")

        customer_client.post(
            reverse("lfs_checkout_addresses"),
            {**address_data("invoice", "US", code="10001", state="NY"), "no_shipping": ""},
        )
        customer_client.post(reverse("lfs_checkout_payment_and_shipping"))
        place_order(customer_client)

        order = Order.objects.get()
        assert order.shipping_address.country.code == "us"
        assert order.payment_method_id != BY_INVOICE


class TestForgedOrderPrices:
    @pytest.mark.parametrize(
        "field",
        ["price", "tax", "shipping_price", "payment_price", "voucher_price", "discount", "total", "price_gross"],
    )
    def test_an_attacker_cannot_set_a_price_of_the_order(self, customer_client, field):
        place_order(customer_client, **{field: "-1000"}, voucher_number="FREE", voucher="FREE")

        order = Order.objects.get()
        assert (order.price, order.shipping_price, order.payment_price) == pytest.approx((101, 1, 0))
        assert order.voucher_price == 0
        assert [(item.product_name, item.price_gross) for item in order.items.all()] == [("Spade", 100)]

    def test_the_order_price_is_the_cart_with_shipping_and_payment(self, customer_client, customer, product, tax):
        PaymentMethod.objects.filter(pk=PRE_PAYMENT).update(price=5, tax=tax)
        rake = Product.objects.create(name="Rake", slug="rake", price=7.5, tax=tax, active=True)
        CartItem.objects.create(cart=Cart.objects.get(user=customer.user), product=rake, amount=2)
        Customer.objects.filter(pk=customer.pk).update(selected_payment_method_id=PRE_PAYMENT)

        place_order(customer_client, price="1")

        order = Order.objects.get()
        assert (order.price, order.payment_price) == pytest.approx((100 + 15 + 1 + 5, 5))


class TestPlacingAnOrderWithoutTheSteps:
    def test_an_attacker_skipping_the_terms_places_no_order(self, customer_client, customer, shop):
        Shop.objects.filter(pk=shop.pk).update(confirm_toc=True)

        place_order(customer_client)

        assert not Order.objects.exists()
        assert Cart.objects.filter(user=customer.user).exists()

    @pytest.mark.xfail(
        strict=True,
        reason=f"check and pay crashes (500, IntegrityError on customer_email) when a visitor skips the addresses, {TODO}",
    )
    def test_a_visitor_skipping_the_addresses_is_sent_back_without_an_order(self, client, product, standard_shipping):
        client.post(reverse("lfs_add_to_cart"), {"action": "add-to-cart", "product_id": product.pk})
        client.raise_request_exception = False

        response = place_order(client)

        assert response.status_code < 500  # first: a failed request leaves the test's transaction unusable
        assert not Order.objects.exists()
        assert CartItem.objects.filter(product=product).exists()

    @pytest.mark.xfail(
        strict=True,
        reason=f"check and pay places the order of a registered customer who skipped the addresses, without any, {TODO}",
    )
    def test_a_customer_skipping_the_addresses_places_no_order_without_an_address(
        self, client, product, standard_shipping
    ):
        User.objects.create_user(username="mallory", password="secret", email="mallory@example.com")
        client.login(username="mallory", password="secret")
        client.post(reverse("lfs_add_to_cart"), {"action": "add-to-cart", "product_id": product.pk})

        place_order(client)

        assert not Order.objects.exists()

    @pytest.mark.xfail(
        strict=True,
        reason=f"check and pay does not send a visitor to the login in a shop that requires an account (500), {TODO}",
    )
    def test_a_visitor_skipping_the_login_the_shop_requires_is_sent_to_the_login_without_an_order(
        self, client, shop, product, standard_shipping
    ):
        Shop.objects.filter(pk=shop.pk).update(checkout_type=CHECKOUT_TYPE_AUTH)
        client.post(reverse("lfs_add_to_cart"), {"action": "add-to-cart", "product_id": product.pk})
        client.raise_request_exception = False

        response = place_order(client)

        assert response.status_code == 302 and response["Location"] == reverse("lfs_checkout_login")
        assert not Order.objects.exists()

    def test_an_attacker_without_a_cart_places_no_order(self, client, shop):
        response = place_order(client)

        assert response.status_code in (200, 302)
        assert not Order.objects.exists()


class TestSomeoneElsesAddress:
    @pytest.fixture
    def victims_address(self, shop: Shop) -> Address:
        """The invoice address of another customer."""
        user = User.objects.create_user(username="victim", password="secret", email="victim@example.com")
        address = Address.objects.create(
            firstname="Victoria", lastname="Victim", line1="Secret Lane 7", city="Munich", zip_code="80331",
            email="victim@example.com", country=Country.objects.get(code="de"),
        )  # fmt: skip
        Customer.objects.create(user=user, selected_invoice_address=address, default_invoice_address=address)
        return address

    @pytest.mark.parametrize("field", ["invoice-id", "shipping-id", "invoice_address", "invoice_address_id", "id"])
    def test_an_attacker_cannot_order_with_or_change_someone_elses_address(
        self, customer_client, customer, victims_address, field
    ):
        customer_client.post(
            reverse("lfs_checkout_addresses"),
            {**address_data("invoice", firstname="Mallory"), field: victims_address.pk, "no_shipping": ""},
        )
        place_order(customer_client, invoice_address=str(victims_address.pk), shipping_address=str(victims_address.pk))

        victims_address.refresh_from_db()
        assert (victims_address.firstname, victims_address.line1, victims_address.order_id) == (
            "Victoria",
            "Secret Lane 7",
            None,
        )
        order = Order.objects.get()
        assert (order.invoice_address.firstname, order.shipping_address.firstname) == ("Mallory", "Mallory")
        assert order.invoice_address.pk != victims_address.pk
