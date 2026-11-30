"""The cart through real requests: adding products (amounts, stock, variants with properties, accessories), the
added-to-cart page, changing amounts, countries and methods, deleting items, prices with discounts and a voucher,
merging the cart of a visitor who logs in, and the snapshot kept for tracking."""

import datetime
import json
from types import SimpleNamespace
from urllib.parse import unquote

import pytest
from django.contrib.auth.models import User
from django.core.cache import cache
from django.core.management import call_command
from django.urls import reverse
from django.utils import translation

from lfs.cart.models import Cart, CartItem
from lfs.catalog.models import (
    Category,
    DeliveryTime,
    GroupsPropertiesRelation,
    Product,
    ProductAccessories,
    Property,
    PropertyGroup,
    PropertyOption,
)
from lfs.customer.models import Customer
from lfs.catalog.settings import (
    CONFIGURABLE_PRODUCT,
    DELIVERY_TIME_UNIT_DAYS,
    PROPERTY_SELECT_FIELD,
    PROPERTY_TEXT_FIELD,
)
from lfs.discounts.models import Discount
from lfs.discounts.settings import DISCOUNT_TYPE_ABSOLUTE
from lfs.payment.models import PaymentMethod
from lfs.shipping.models import ShippingMethod
from lfs.tax.models import Tax
from lfs.voucher.models import Voucher
from lfs.voucher.settings import ABSOLUTE

pytestmark = pytest.mark.django_db

TODAY = datetime.date.today()


@pytest.fixture(autouse=True)
def shop():
    """LFS's default shop; the cache is emptied as carts and their items are cached by id, and SQLite hands out the
    same ids again after a test's rollback."""
    cache.clear()
    call_command("loaddata", "lfs_shop.xml", verbosity=0)


@pytest.fixture
def tax():
    return Tax.objects.create(rate=19)


@pytest.fixture
def product(tax):
    """An active product that costs 10 (gross)."""
    return Product.objects.create(name="Spade", slug="spade", sku="sku-spade", price=10, tax=tax, active=True)


@pytest.fixture
def shirt():
    """A configurable shirt with a colour (Red costs 2 more) and a printed text."""
    group = PropertyGroup.objects.create(name="T-Shirts")
    colour = Property.objects.create(name="colour", title="Colour", type=PROPERTY_SELECT_FIELD, position=1)
    text = Property.objects.create(name="text", title="Text", type=PROPERTY_TEXT_FIELD, position=2)
    for prop in (colour, text):
        GroupsPropertiesRelation.objects.create(group=group, property=prop)
    shirt = Product.objects.create(name="Shirt", slug="shirt", price=5, active=True, sub_type=CONFIGURABLE_PRODUCT)
    group.products.set([shirt])
    red = PropertyOption.objects.create(property=colour, name="Red", price=2)
    return SimpleNamespace(
        product=shirt,
        red={f"property-{group.pk}-{colour.pk}": red.pk},  # the form field and value for a red shirt
        text_field=f"property-{group.pk}-{text.pk}",
    )


def add(client, product: Product, quantity=None, **extra):
    """Add the product to the cart as the product page does."""
    data = {"action": "add-to-cart", "product_id": product.pk, **extra}
    if quantity is not None:
        data["quantity"] = quantity
    return client.post(reverse("lfs_add_to_cart"), data)


def items_of(cart: Cart) -> list[tuple[str, float]]:
    return [(item.product.name, item.amount) for item in CartItem.objects.filter(cart=cart).order_by("pk")]


def the_cart() -> Cart:
    return Cart.objects.get()


def message_of(response) -> str:
    """The message LFS shows on the next page, stored in a cookie."""
    return unquote(response.cookies["message"].value) if "message" in response.cookies else ""


def refresh(client, item: CartItem, amount, **extra):
    """Send the cart form, as the cart page does after a change."""
    data = {
        "amount-cart-item_%s" % item.pk: amount,
        "shipping_method": ShippingMethod.objects.first().pk,
        "payment_method": PaymentMethod.objects.first().pk,
        **extra,
    }
    return client.post(reverse("lfs_refresh_cart"), data)


@pytest.fixture
def shipping(tax):
    return ShippingMethod.objects.create(name="Standard", active=True, price=1, tax=tax)


@pytest.fixture
def order_time():
    return DeliveryTime.objects.create(min=1, max=2, unit=DELIVERY_TIME_UNIT_DAYS)


class TestAdding:
    def test_without_a_quantity_adds_one_each_time(self, client, product):
        add(client, product)
        response = add(client, product)

        assert items_of(the_cart()) == [("Spade", 2)]
        assert response["Location"] == reverse("lfs_added_to_cart")

    def test_with_a_quantity_adds_that_many_each_time(self, client, product):
        add(client, product, 2)
        add(client, product, 2)

        assert items_of(the_cart()) == [("Spade", 4)]

    @pytest.mark.parametrize("change", [{"active": False}, {"deliverable": False}])
    def test_a_product_that_is_not_for_sale_cannot_be_added(self, client, product, change):
        Product.objects.filter(pk=product.pk).update(**change)

        assert add(client, product).status_code == 404
        assert not CartItem.objects.exists()

    def test_a_product_out_of_stock_cannot_be_added(self, client, product):
        Product.objects.filter(pk=product.pk).update(manage_stock_amount=True, stock_amount=0)

        assert add(client, product).status_code == 404

    @pytest.mark.parametrize(
        "stock, message",
        [
            (1, "Sorry, but 'Spade' is only one time available."),
            (2, "Sorry, but 'Spade' is only 2.0 times available."),
        ],
    )
    def test_more_than_in_stock_adds_what_is_there_and_says_so(self, client, product, stock, message):
        Product.objects.filter(pk=product.pk).update(manage_stock_amount=True, stock_amount=stock)

        response = add(client, product, 3)

        assert items_of(the_cart()) == [("Spade", stock)]
        assert message_of(response) == message

    @pytest.mark.parametrize("change", ["order_time", "no_stock_management"])
    def test_more_than_in_stock_is_fine_if_it_can_be_ordered_or_stock_is_not_managed(
        self, client, product, order_time, change
    ):
        fields = {"manage_stock_amount": change == "order_time", "stock_amount": 1}
        if change == "order_time":
            fields["order_time"] = order_time
        Product.objects.filter(pk=product.pk).update(**fields)

        response = add(client, product, 3)

        assert items_of(the_cart()) == [("Spade", 3)]
        assert message_of(response) == ""

    def test_variants_of_a_configurable_product_are_kept_apart(self, client):
        group = PropertyGroup.objects.create(name="T-Shirts")
        length = Property.objects.create(name="Length", type=PROPERTY_TEXT_FIELD)
        GroupsPropertiesRelation.objects.create(group=group, property=length)
        shirt = Product.objects.create(name="Shirt", slug="shirt", price=5, active=True, sub_type=CONFIGURABLE_PRODUCT)
        group.products.set([shirt])
        field = f"property-{group.pk}-{length.pk}"

        add(client, shirt, 1, **{field: "A"})
        add(client, shirt, 10, **{field: "B"})
        add(client, shirt, 2, **{field: "A"})

        cart = the_cart()
        assert [(i.amount, [p.value for p in i.properties.all()]) for i in CartItem.objects.filter(cart=cart)] == [
            (3, ["A"]),
            (10, ["B"]),
        ]

    def test_the_cart_shows_the_chosen_values_of_a_variant(self, client, shirt):
        add(client, shirt.product, 1, **shirt.red, **{shirt.text_field: "Hello"})

        item = client.get(reverse("lfs_cart")).context["cart_items"][0]["obj"]

        assert [(p["title"], p["value"], p["price"]) for p in item.get_properties()] == [
            ("Colour", "Red", 2.0),
            ("Text", "Hello", ""),
        ]

    def test_adds_the_chosen_accessories_with_their_quantities(self, client, product, tax):
        rake = Product.objects.create(name="Rake", slug="rake", price=5, tax=tax, active=True)

        add(client, product, 1, **{f"accessory-{rake.pk}": "on", f"quantity-{rake.pk}": 2})

        assert items_of(the_cart()) == [("Spade", 1), ("Rake", 2)]

    @pytest.mark.parametrize("change", [{"active": False}, {"deliverable": False}])
    def test_an_accessory_that_is_not_for_sale_is_left_out(self, client, product, tax, change):
        rake = Product.objects.create(name="Rake", slug="rake", price=5, tax=tax, **({"active": True} | change))

        add(client, product, 1, **{f"accessory-{rake.pk}": "on", f"quantity-{rake.pk}": 2})

        assert items_of(the_cart()) == [("Spade", 1)]

    def test_keeps_the_added_items_for_the_tracking(self, client, product):
        add(client, product, 2)

        tracking = client.session["added_to_cart_tracking"]
        assert tracking == {
            "currency": "EUR",
            "value": 20.0,
            "line_items": [{"sku": "sku-spade", "name": "Spade", "price": 10.0, "quantity": 2.0}],
        }


class TestAddedToCart:
    def test_shows_the_added_product_and_its_accessories(self, client, product, tax):
        rake = Product.objects.create(name="Rake", slug="rake", price=5, tax=tax, active=True)
        ProductAccessories.objects.create(product=product, accessory=rake, quantity=1)
        add(client, product, 2)

        response = client.get(reverse("lfs_added_to_cart"), HTTP_REFERER="/category-garden/")

        assert response.context["product"] == product
        assert [pa.accessory for pa in response.context["product_accessories"]] == [rake]
        assert response.context["shopping_url"] == "/category-garden/"
        assert response.context["total"] == 20.0

    def test_an_accessory_can_be_added_from_there(self, client, product, tax):
        rake = Product.objects.create(name="Rake", slug="rake", price=5, tax=tax, active=True)
        add(client, product)

        response = client.post(reverse("lfs_add_accessory_to_cart", args=[rake.pk]), {"quantity": 3})

        assert items_of(the_cart()) == [("Spade", 1), ("Rake", 3)]
        assert response.context["total"] == 25.0

    @pytest.mark.parametrize("change", [{"active": False}, {"deliverable": False}])
    def test_an_accessory_that_is_not_for_sale_cannot_be_added_from_there(self, client, product, tax, change):
        rake = Product.objects.create(name="Rake", slug="rake", price=5, tax=tax, **({"active": True} | change))
        add(client, product)

        response = client.post(reverse("lfs_add_accessory_to_cart", args=[rake.pk]), {"quantity": 3})

        assert response.status_code == 404
        assert items_of(the_cart()) == [("Spade", 1)]


class TestTheCart:
    def test_shows_the_prices_of_its_active_products(self, client, product, tax):
        add(client, Product.objects.create(name="Fork", slug="fork", price=100, tax=tax, active=True))
        add(client, product)
        hidden = Product.objects.create(name="Hidden", slug="hidden", price=1000, tax=tax, active=True)
        add(client, hidden)
        Product.objects.filter(pk=hidden.pk).update(active=False)

        response = client.get(reverse("lfs_cart"))

        cart = response.context["cart"]
        request = response.wsgi_request
        assert [i["product"].name for i in response.context["cart_items"]] == ["Fork", "Spade"]
        assert (cart.get_price_gross(request), round(cart.get_price_net(request), 2)) == (110.0, 92.44)
        assert round(cart.get_tax(request), 2) == 17.56
        assert response.context["cart_items_count"] == 2

    def test_an_item_that_ran_out_of_stock_is_reduced_or_removed(self, client, product):
        add(client, product, 3)
        Product.objects.filter(pk=product.pk).update(manage_stock_amount=True, stock_amount=2)

        assert [i["quantity"] for i in client.get(reverse("lfs_cart")).context["cart_items"]] == [2]

        Product.objects.filter(pk=product.pk).update(stock_amount=0)

        assert client.get(reverse("lfs_cart")).context["cart_items"] == []
        assert not CartItem.objects.exists()

    def test_without_a_cart_offers_to_go_on_shopping_in_the_last_category(self, client):
        category = Category.objects.create(name="Garden", slug="garden")
        session = client.session
        session["last_category"] = category.pk
        session.save()

        assert client.get(reverse("lfs_cart")).context["shopping_url"] == category.get_absolute_url()

    def test_shows_the_tracking_of_the_added_items_once(self, client, product):
        add(client, product)

        first = client.get(reverse("lfs_cart"))
        second = client.get(reverse("lfs_cart"))

        assert [i["name"] for i in first.context["added_to_cart_tracking"]["line_items"]] == ["Spade"]
        assert second.context["added_to_cart_tracking"] is None

    def test_combines_summing_discounts_and_voucher_when_they_beat_the_best_single_discount(self, client, product, tax):
        Discount.objects.create(name="Summer", active=True, value=3, type=DISCOUNT_TYPE_ABSOLUTE, tax=tax, sums_up=True)
        Discount.objects.create(
            name="Special offer", active=True, value=2, type=DISCOUNT_TYPE_ABSOLUTE, tax=tax, sums_up=False
        )
        Voucher.objects.create(
            number="AAAA", kind_of=ABSOLUTE, value=1, sums_up=True, start_date=TODAY, end_date=TODAY, tax=tax
        )
        add(client, product, 2)
        session = client.session
        session["voucher"] = "AAAA"
        session.save()

        response = client.get(reverse("lfs_cart"))

        assert [d["name"] for d in response.context["discounts"]] == ["Summer"]
        assert (response.context["display_voucher"], response.context["voucher_number"]) == (True, "AAAA")


class TestRefreshing:
    @pytest.fixture
    def item(self, client, product, shipping):
        add(client, product)
        return CartItem.objects.get()

    def test_changes_the_amount(self, client, item):
        response = refresh(client, item, 3)

        assert items_of(the_cart()) == [("Spade", 3)]
        assert json.loads(response.content)["message"] == ""

    def test_amount_zero_removes_the_item(self, client, item):
        refresh(client, item, 0)

        assert not CartItem.objects.exists()

    @pytest.mark.parametrize(
        "stock, message",
        [
            (1, "Es tut uns leid, 'Spade' ist nur noch einmal im Lager."),
            (2, "Es tut uns leid, 'Spade' ist nur noch 2.0 Mal im Lager."),
        ],
    )
    def test_more_than_in_stock_keeps_what_is_there_and_says_so_in_the_shops_language(
        self, client, item, product, stock, message
    ):
        Product.objects.filter(pk=product.pk).update(manage_stock_amount=True, stock_amount=stock)

        with translation.override("de"):
            response = refresh(client, item, 3)

        assert items_of(the_cart()) == [("Spade", stock)]
        assert json.loads(response.content)["message"] == message

    def test_more_than_in_stock_is_fine_if_the_product_can_be_ordered(self, client, item, product, order_time):
        Product.objects.filter(pk=product.pk).update(manage_stock_amount=True, stock_amount=1, order_time=order_time)

        refresh(client, item, 3)

        assert items_of(the_cart()) == [("Spade", 3)]

    def test_an_item_out_of_stock_leaves_an_empty_cart(self, client, item, product):
        Product.objects.filter(pk=product.pk).update(manage_stock_amount=True, stock_amount=0)

        response = refresh(client, item, 2)

        assert not CartItem.objects.exists()
        assert response.status_code == 200

    @pytest.fixture
    def express(self, tax):
        """Created before the item: LFS caches the active shipping methods when the cart is first used."""
        return ShippingMethod.objects.create(name="Express", active=True, price=5, tax=tax)

    def test_keeps_the_chosen_shipping_and_payment_method(self, client, express, item):
        prepayment = PaymentMethod.objects.get(name="Prepayment")

        refresh(client, item, 1, shipping_method=express.pk, payment_method=prepayment.pk)

        response = client.get(reverse("lfs_cart"))
        assert response.context["selected_shipping_method"] == express
        assert response.context["selected_payment_method"] == prepayment

    def test_a_shipping_method_that_cannot_be_used_is_replaced(self, client, item, tax):
        closed = ShippingMethod.objects.create(name="Closed", active=False, price=5, tax=tax)

        refresh(client, item, 1, shipping_method=closed.pk)

        assert client.get(reverse("lfs_cart")).context["selected_shipping_method"] != closed

    def test_a_chosen_country_becomes_the_country_of_both_addresses(self, client, item):
        response = refresh(client, item, 1, country="at")

        customer = Customer.objects.get()
        assert response.status_code == 200
        assert customer.selected_shipping_address.country.code == "at"
        assert customer.selected_invoice_address.country.code == "at"
        assert client.get(reverse("lfs_cart")).context["selected_country"].code == "at"

    def test_without_a_cart_there_is_nothing_to_refresh(self, client):
        assert client.post(reverse("lfs_refresh_cart"), {}).status_code == 404


class TestDeleting:
    def test_deletes_an_item_of_the_own_cart(self, client, product):
        add(client, product)

        response = client.get(reverse("lfs_delete_cart_item", args=[CartItem.objects.get().pk]))

        assert response.status_code == 200
        assert not CartItem.objects.exists()

    def test_an_item_of_another_cart_is_left_alone(self, client, product):
        add(client, product)
        other = CartItem.objects.create(cart=Cart.objects.create(session="other"), product=product, amount=1)

        response = client.get(reverse("lfs_delete_cart_item", args=[other.pk]))

        assert response.status_code == 404
        assert CartItem.objects.filter(pk=other.pk).exists()


class TestLoggingIn:
    @pytest.fixture
    def joe(self):
        return User.objects.create_user(username="joe", password="secret", email="joe@example.com")

    def log_in(self, client):
        client.post(reverse("lfs_login"), {"action": "login", "username": "joe", "password": "secret"})

    def test_the_visitors_cart_becomes_the_customers_cart(self, client, product, joe):
        add(client, product)

        self.log_in(client)

        assert items_of(Cart.objects.get(user=joe)) == [("Spade", 1)]

    def test_a_logged_in_customer_keeps_the_cart(self, client, product, joe):
        self.log_in(client)
        add(client, product)

        response = client.get(reverse("lfs_cart"))

        assert response.context["cart"].user == joe
        assert [i["product"] for i in response.context["cart_items"]] == [product]

    def test_the_same_variant_is_summed_up_when_the_carts_are_merged(self, client, shirt, joe):
        self.log_in(client)
        add(client, shirt.product, 1, **shirt.red)
        client.logout()

        add(client, shirt.product, 2, **shirt.red)
        self.log_in(client)

        assert [(i.amount, i.get_properties()[0]["value"]) for i in Cart.objects.get(user=joe).get_items()] == [
            (3, "Red")
        ]

    def test_the_visitors_items_are_added_to_the_customers_cart(self, client, product, joe):
        add(client, product)
        self.log_in(client)
        client.logout()

        add(client, product, 2)
        self.log_in(client)

        assert items_of(Cart.objects.get(user=joe)) == [("Spade", 3)]
        assert Cart.objects.count() == 1


class TestPriceCalculation:
    """A configurable product can compute its price from a formula the manager enters."""

    @pytest.fixture
    def sign(self, tax):
        return Product.objects.create(
            name="Sign",
            slug="sign",
            price=10,
            tax=tax,
            active=True,
            sub_type=CONFIGURABLE_PRODUCT,
            active_price_calculation=True,
        )

    def test_the_formula_gives_the_price(self, client, sign):
        Product.objects.filter(pk=sign.pk).update(price_calculation="number(3) * product(price)")
        add(client, sign)

        response = client.get(reverse("lfs_cart"))

        assert response.context["cart"].get_price_gross(response.wsgi_request) == 30.0

    def test_a_broken_formula_falls_back_to_the_price_and_is_logged(self, client, sign, caplog):
        Product.objects.filter(pk=sign.pk).update(price_calculation="number(3) *")
        add(client, sign)

        response = client.get(reverse("lfs_cart"))

        assert response.context["cart"].get_price_gross(response.wsgi_request) == 10.0
        failures = [r for r in caplog.records if r.name == "lfs.cart.models" and r.exc_info]
        assert failures and "sign" in failures[0].getMessage()
