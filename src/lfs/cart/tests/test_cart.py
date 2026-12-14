"""The cart through real requests: adding products (amounts, stock, variants with properties, accessories), the
added-to-cart page, changing amounts, countries and methods, deleting items, prices with discounts and a voucher,
merging the cart of a visitor who logs in, and the snapshot kept for tracking."""

from decimal import Decimal

import datetime
import json
import pickle
from types import SimpleNamespace

import pytest
from django.contrib.auth.models import User
from django.contrib.sessions.backends.db import SessionStore
from django.contrib.messages import get_messages
from django.urls import reverse
from django.utils import translation

from lfs.cart.models import Cart, CartItem
from lfs.catalog.models import (
    Category,
    DeliveryTime,
    GroupsPropertiesRelation,
    Product,
    ProductAccessories,
    ProductPropertyValue,
    Property,
    PropertyGroup,
    PropertyOption,
)
from lfs.customer.models import Customer
from lfs.catalog.settings import (
    CONFIGURABLE_PRODUCT,
    DELIVERY_TIME_UNIT_DAYS,
    PROPERTY_NUMBER_FIELD,
    PROPERTY_SELECT_FIELD,
    PROPERTY_TEXT_FIELD,
    PROPERTY_VALUE_TYPE_DISPLAY,
)
from lfs.discounts.models import Discount
from lfs.discounts.settings import DISCOUNT_TYPE_ABSOLUTE
from lfs.payment.models import PaymentMethod
from lfs.shipping.models import ShippingMethod
from lfs.tax.models import Tax
from lfs.voucher.models import Voucher
from lfs.voucher.settings import ABSOLUTE

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("shop")]

TODAY = datetime.date.today()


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
    colour = Property.objects.create(
        name="colour", title="Colour", type=PROPERTY_SELECT_FIELD, position=1, configurable=True
    )
    text = Property.objects.create(name="text", title="Text", type=PROPERTY_TEXT_FIELD, position=2, configurable=True)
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


def add(client, product: Product, quantity=None, headers=None, **extra):
    """Add the product to the cart as the product page does."""
    data = {"action": "add-to-cart", "product_id": product.pk, **extra}
    if quantity is not None:
        data["quantity"] = quantity
    return client.post(reverse("lfs_add_to_cart"), data, headers=headers)


def items_of(cart: Cart) -> list[tuple[str, float]]:
    return [(item.product.name, item.amount) for item in CartItem.objects.filter(cart=cart).order_by("pk")]


def the_cart() -> Cart:
    return Cart.objects.get()


def message_of(response) -> str:
    """The messages LFS shows on the next page, joined by spaces."""
    return " ".join(str(m) for m in get_messages(response.wsgi_request))


def refresh(client, item: CartItem, amount, **extra):
    """Send the cart form, as the cart page does after a change."""
    data = {"amount-cart-item_%s" % item.pk: amount, **extra}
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
        length = Property.objects.create(name="Length", type=PROPERTY_TEXT_FIELD, configurable=True)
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
        Category.objects.create(name="Garden", slug="garden").products.set([product])

        add(client, product, 2)

        tracking = client.session["added_to_cart_tracking"]
        assert tracking == {
            "currency": "EUR",
            "value": 20.0,
            "line_items": [{"sku": "sku-spade", "name": "Spade", "category": "Garden", "price": 10.0, "quantity": 2.0}],
        }


JSON = {"Accept": "application/json"}


class TestConfigurableNumbers:
    """The server alone checks the numbers a customer enters for a configurable product."""

    @pytest.fixture
    def gate(self, tax):
        """A gate whose width (0.6 to 1.6 m in steps of 0.1) and height (1 to 2 m) the customer enters."""
        group = PropertyGroup.objects.create(name="Gates")
        fields = {}
        for name, low, high in (("Width", 0.6, 1.6), ("Height", 1, 2)):
            prop = Property.objects.create(
                name=name,
                title=name,
                type=PROPERTY_NUMBER_FIELD,
                unit="m",
                unit_min=low,
                unit_max=high,
                unit_step=0.1,
                configurable=True,
            )
            GroupsPropertiesRelation.objects.create(group=group, property=prop)
            fields[name] = f"property-{group.pk}-{prop.pk}"
        gate = Product.objects.create(
            name="Gate", slug="gate", price=100, tax=tax, active=True, sub_type=CONFIGURABLE_PRODUCT
        )
        group.products.set([gate])
        return SimpleNamespace(product=gate, width=fields["Width"], height=fields["Height"])

    def test_valid_numbers_add_the_gate(self, client, gate):
        response = add(client, gate.product, 1, **{gate.width: "1.2", gate.height: "1.5"})

        assert response["Location"] == reverse("lfs_added_to_cart")
        assert items_of(the_cart()) == [("Gate", 1)]

    @pytest.mark.parametrize(
        "width, error",
        [
            ("", "Width must be given."),
            ("  ", "Width must be given."),
            ("wide", "Width must be a number."),
            ("0.3", "Width must be between 0.6 and 1.6 m."),
            ("1.65", "Width must be between 0.6 and 1.6 m."),
            ("1.25", "Your entered value for Width (1.25) is not in valid step width, which is 0.1."),
        ],
    )
    def test_a_wrong_number_sends_the_customer_back_with_the_error(self, client, gate, width, error):
        response = add(client, gate.product, 1, **{gate.width: width, gate.height: "1.5"})

        assert response["Location"] == gate.product.get_absolute_url()
        assert message_of(response) == error
        assert not CartItem.objects.exists()

    @pytest.mark.parametrize(
        "width, error",
        [
            ("0.3", "Width muss zwischen 0,6 und 1,6 m liegen."),
            ("1.25", "Ihre Eingabe für Width (1,25) ist nicht in der gültigen Schrittweite. Diese ist: 0,1"),
        ],
    )
    def test_the_numbers_in_the_error_are_written_as_in_the_shops_language(self, client, gate, width, error):
        with translation.override("de"):
            response = add(client, gate.product, 1, **{gate.width: width, gate.height: "1.5"})

        assert message_of(response) == error

    def test_the_product_page_asking_for_json_gets_the_error_of_each_field(self, client, gate):
        response = add(client, gate.product, 1, headers=JSON, **{gate.width: "", gate.height: "3"})

        assert response.status_code == 422
        assert response.json() == {
            "errors": {
                gate.width: "Width must be given.",
                gate.height: "Height must be between 1.0 and 2.0 m.",
            }
        }
        assert not CartItem.objects.exists()

    def test_the_product_page_asking_for_json_gets_the_page_to_open_when_the_numbers_are_valid(self, client, gate):
        """The script opens that page itself: a redirect would make fetch load it and use up its messages."""
        response = add(client, gate.product, 1, headers=JSON, **{gate.width: "1.2", gate.height: "1.5"})

        assert response.json() == {"url": reverse("lfs_added_to_cart")}
        assert items_of(the_cart()) == [("Gate", 1)]

    def test_the_page_the_product_page_opens_shows_the_stock_message_and_gets_the_tracking(
        self, client, gate, settings
    ):
        settings.LFS_AFTER_ADD_TO_CART = "lfs_cart"
        Product.objects.filter(pk=gate.product.pk).update(manage_stock_amount=True, stock_amount=1)
        answer = add(client, gate.product, 2, headers=JSON, **{gate.width: "1.2", gate.height: "1.5"})

        response = client.get(answer.json()["url"])

        assert response.request["PATH_INFO"] == reverse("lfs_cart")
        assert "Sorry, but &#x27;Gate&#x27; is only one time available." in response.content.decode()
        assert response.context["added_to_cart_tracking"] is not None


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

    def test_adding_the_product_again_shows_the_amount_now_in_the_cart(self, client, product):
        add(client, product, 2)
        add(client, product, 3)

        response = client.get(reverse("lfs_added_to_cart"))

        assert [i["quantity"] for i in response.context["cart_items"]] == [5]
        assert response.context["total"] == 50.0

    def test_an_accessory_can_be_added_from_there(self, client, product, tax):
        rake = Product.objects.create(name="Rake", slug="rake", price=5, tax=tax, active=True)
        add(client, product)

        response = client.post(reverse("lfs_add_accessory_to_cart", args=[rake.pk]), {"quantity": 3})

        assert items_of(the_cart()) == [("Spade", 1), ("Rake", 3)]
        assert response.context["total"] == 25.0

    def test_an_accessory_cut_to_its_stock_tells_the_customer_so(self, client, product, tax):
        rake = Product.objects.create(
            name="Rake", slug="rake", price=5, tax=tax, active=True, manage_stock_amount=True, stock_amount=1
        )
        add(client, product)

        response = client.post(
            reverse("lfs_add_accessory_to_cart", args=[rake.pk]), {"quantity": 5}, headers={"HX-Request": "true"}
        )

        assert items_of(the_cart()) == [("Spade", 1), ("Rake", 1)]
        assert "Sorry, but &#x27;Rake&#x27; is only one time available." in response.content.decode()

    def test_an_accessory_is_added_to_a_new_cart_when_there_is_none(self, client, tax):
        """The session may have expired since the page was loaded; this raised an AttributeError (500)."""
        rake = Product.objects.create(name="Rake", slug="rake", price=5, tax=tax, active=True)

        response = client.post(reverse("lfs_add_accessory_to_cart", args=[rake.pk]), {"quantity": 3})

        assert items_of(the_cart()) == [("Rake", 3)]
        assert response.context["total"] == 15.0

    @pytest.mark.parametrize("change", [{"active": False}, {"deliverable": False}])
    def test_an_accessory_that_is_not_for_sale_cannot_be_added_from_there(self, client, product, tax, change):
        rake = Product.objects.create(name="Rake", slug="rake", price=5, tax=tax, **({"active": True} | change))
        add(client, product)

        response = client.post(reverse("lfs_add_accessory_to_cart", args=[rake.pk]), {"quantity": 3})

        assert response.status_code == 404
        assert items_of(the_cart()) == [("Spade", 1)]

    def test_a_configurable_accessory_sends_the_customer_to_its_page_to_configure_it(self, client, product, shirt):
        """It needs the customer's choices; adding it without them raised an AttributeError (500)."""
        add(client, product)

        response = client.post(reverse("lfs_add_accessory_to_cart", args=[shirt.product.pk]), {"quantity": 1})

        assert response.status_code == 302
        assert response["Location"] == shirt.product.get_absolute_url()
        assert items_of(the_cart()) == [("Spade", 1)]

    def test_a_configurable_accessory_sends_htmx_to_its_page_to_configure_it(self, client, product, shirt):
        """htmx would swap a redirected page into the list of added items; HX-Redirect makes it load the page."""
        add(client, product)

        response = client.post(
            reverse("lfs_add_accessory_to_cart", args=[shirt.product.pk]),
            {"quantity": 1},
            headers={"HX-Request": "true"},
        )

        assert response.status_code == 200
        assert response["HX-Redirect"] == shirt.product.get_absolute_url()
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
        # The tax is rounded per line: 15.97 + 1.60, not 19 % of 110 (17.56).
        assert (cart.get_price_gross(request), cart.get_price_net(request), cart.get_tax(request)) == (
            Decimal("110.00"),
            Decimal("92.43"),
            Decimal("17.57"),
        )
        assert response.context["cart_items_count"] == 2

    def test_an_item_that_ran_out_of_stock_is_reduced_or_removed(self, client, product):
        add(client, product, 3)
        Product.objects.filter(pk=product.pk).update(manage_stock_amount=True, stock_amount=2)

        assert [i["quantity"] for i in client.get(reverse("lfs_cart")).context["cart_items"]] == [2]

        Product.objects.filter(pk=product.pk).update(stock_amount=0)

        assert client.get(reverse("lfs_cart")).context["cart_items"] == []
        assert not CartItem.objects.exists()

    def test_shows_the_goods_without_shipping_and_payment_which_the_checkout_adds(self, client, product, shipping):
        PaymentMethod.objects.filter(name="Prepayment").update(price=2, tax=shipping.tax)
        add(client, product, 2)

        content = client.get(reverse("lfs_cart")).content.decode()

        for field in ("country", "shipping_method", "payment_method"):
            assert f'name="{field}"' not in content
        # 2 x 10.00, without the shipping method's 1.00 and the payment method's 2.00
        text = " ".join(content.split())
        assert "Total: 20.00 EUR" in text
        assert "Inclusive VAT: 3.19 EUR" in text
        assert "plus shipping costs" in text

    def test_shows_several_displayed_values_of_a_property_in_one_line(self, client, product):
        hand = Property.objects.create(
            name="hand", title="DIN Richtung", type=PROPERTY_SELECT_FIELD, display_on_product=True, position=1
        )
        right = PropertyOption.objects.create(name="rechts", property=hand, position=2)
        left = PropertyOption.objects.create(name="links", property=hand, position=1)
        for option in (right, left):
            ProductPropertyValue.objects.create(
                product=product, property=hand, value=str(option.pk), type=PROPERTY_VALUE_TYPE_DISPLAY
            )
        add(client, product)

        text = " ".join(client.get(reverse("lfs_cart")).content.decode().split())

        assert text.count("<dt>DIN Richtung</dt>") == 1
        assert "<dt>DIN Richtung</dt><dd>links, rechts</dd>" in text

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

    def test_leaves_out_a_voucher_that_does_not_sum_up_when_the_summing_discounts_give_more(self, client, product):
        for name, value in (("Summer", 5), ("Loyalty", 3)):
            Discount.objects.create(name=name, active=True, value=value, type=DISCOUNT_TYPE_ABSOLUTE, sums_up=True)
        Voucher.objects.create(
            number="AAAA", kind_of=ABSOLUTE, value=3, sums_up=False, start_date=TODAY, end_date=TODAY
        )
        add(client, product, 10)
        session = client.session
        session["voucher"] = "AAAA"
        session.save()

        response = client.get(reverse("lfs_cart"))

        assert sorted(d["name"] for d in response.context["discounts"]) == ["Loyalty", "Summer"]
        assert response.context["display_voucher"] is False
        # 10 x 10.00, less 5 + 3; not less the voucher's 3 on top
        assert "Total: 92.00 EUR" in " ".join(response.content.decode().split())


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

    def test_keeps_a_shipping_and_payment_method_sent_by_a_theme_that_still_offers_them(self, client, express, item):
        prepayment = PaymentMethod.objects.get(name="Prepayment")

        refresh(client, item, 1, shipping_method=express.pk, payment_method=prepayment.pk)

        customer = Customer.objects.get()
        assert (customer.selected_shipping_method, customer.selected_payment_method) == (express, prepayment)

    def test_a_change_of_the_amount_keeps_the_chosen_shipping_and_payment_method(self, client, express, item):
        prepayment = PaymentMethod.objects.get(name="Prepayment")
        refresh(client, item, 1, shipping_method=express.pk, payment_method=prepayment.pk)

        response = refresh(client, item, 2)

        customer = Customer.objects.get()
        assert "Total: 20.00 EUR" in " ".join(json.loads(response.content)["html"].split())
        assert (customer.selected_shipping_method, customer.selected_payment_method) == (express, prepayment)

    def test_a_shipping_method_that_cannot_be_used_is_replaced(self, client, item, tax):
        closed = ShippingMethod.objects.create(name="Closed", active=False, price=5, tax=tax)

        refresh(client, item, 1, shipping_method=closed.pk)

        customer = Customer.objects.get()
        assert customer.selected_shipping_method is not None
        assert customer.selected_shipping_method != closed

    def test_a_chosen_country_becomes_the_country_of_both_addresses(self, client, item):
        response = refresh(client, item, 1, country="at")

        customer = Customer.objects.get()
        assert response.status_code == 200
        assert customer.selected_shipping_address.country.code == "at"
        assert customer.selected_invoice_address.country.code == "at"
        assert customer.selected_country.code == "at"

    def test_without_a_cart_there_is_nothing_to_refresh(self, client):
        assert client.post(reverse("lfs_refresh_cart"), {}).status_code == 404


class TestDeleting:
    def test_deletes_an_item_of_the_own_cart(self, client, product):
        add(client, product)

        response = client.post(reverse("lfs_delete_cart_item", args=[CartItem.objects.get().pk]))

        assert response.status_code == 200
        assert not CartItem.objects.exists()

    def test_an_item_of_another_cart_is_left_alone(self, client, product):
        add(client, product)
        other = CartItem.objects.create(cart=Cart.objects.create(session="other"), product=product, amount=1)

        response = client.post(reverse("lfs_delete_cart_item", args=[other.pk]))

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

    def test_the_formula_keeps_precedence_parentheses_and_signs(self, client, sign):
        Product.objects.filter(pk=sign.pk).update(price_calculation="( number(3) + 2 ) * product(price) / 2 - -1")
        add(client, sign)

        response = client.get(reverse("lfs_cart"))

        assert response.context["cart"].get_price_gross(response.wsgi_request) == 26.0

    @pytest.mark.parametrize("formula", ["len('abcd')", "2 ** 3", "[4][0]", "4 if 1 else 0"])
    def test_a_formula_with_more_than_arithmetic_is_not_run(self, client, sign, formula):
        """The formula used to go through ``eval``, so a manager account could run any Python code on the server."""
        Product.objects.filter(pk=sign.pk).update(price_calculation=formula)
        add(client, sign)

        response = client.get(reverse("lfs_cart"))

        assert response.context["cart"].get_price_gross(response.wsgi_request) == 10.0

    def test_a_broken_formula_falls_back_to_the_price_and_is_logged(self, client, sign, caplog):
        Product.objects.filter(pk=sign.pk).update(price_calculation="number(3) *")
        add(client, sign)

        response = client.get(reverse("lfs_cart"))

        assert response.context["cart"].get_price_gross(response.wsgi_request) == 10.0
        failures = [r for r in caplog.records if r.name == "lfs.cart.models" and r.exc_info]
        assert failures and "sign" in failures[0].getMessage()


class TestSessionsFromBeforeJson:
    """LFS stored sessions with pickle until it switched to Django's JSON serializer; such sessions remain after the
    update."""

    class _Pickle:
        """The format of the sessions stored before the switch."""

        def dumps(self, obj):
            return pickle.dumps(obj)

        def loads(self, data):
            return pickle.loads(data)

    def test_a_visitor_with_an_old_session_keeps_the_cart(self, client, product):
        add(client, product)
        old = SessionStore(session_key=client.session.session_key)
        old.serializer = self._Pickle
        old.update({"cart_items": list(CartItem.objects.all())})
        old.save()

        response = client.get(reverse("lfs_cart"))

        assert response.status_code == 200
        assert items_of(response.context["cart"]) == [("Spade", 1)]
