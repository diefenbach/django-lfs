"""Attacks on the cart through its real views (add to cart, add accessory, refresh cart, delete cart item): forged
amounts, someone else's cart items, products that are not for sale, invalid choices for configurable products, and
POST fields that try to set a price. Each test asserts that the cart in the database stays as the shop allows."""

import pytest
from django.test import Client
from django.contrib.messages import get_messages
from django.urls import reverse

from lfs.cart.models import Cart, CartItem, CartItemPropertyValue
from lfs.catalog.models import (
    GroupsPropertiesRelation,
    Product,
    ProductAccessories,
    Property,
    PropertyGroup,
    PropertyOption,
)
from lfs.catalog.settings import (
    CONFIGURABLE_PRODUCT,
    PRODUCT_WITH_VARIANTS,
    PROPERTY_NUMBER_FIELD,
    PROPERTY_SELECT_FIELD,
    VARIANT,
)
from lfs.payment.models import PaymentMethod
from lfs.shipping.models import ShippingMethod
from lfs.tax.models import Tax

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("shop", "standard_shipping")]

TODO = "see todo 2026-12-05 attack tests"


def add(client: Client, product: Product, **data) -> object:
    """Send the product page's add-to-cart form for the product."""
    return client.post(reverse("lfs_add_to_cart"), {"action": "add-to-cart", "product_id": product.pk, **data})


def refresh(client: Client, **data) -> object:
    """Send the cart form with a valid shipping and payment method, as the cart page does after a change."""
    form = {
        "shipping_method": ShippingMethod.objects.get(name="Standard").pk,
        "payment_method": PaymentMethod.objects.filter(active=True).first().pk,
        **data,
    }
    return client.post(reverse("lfs_refresh_cart"), form)


def amounts(product: Product | None = None) -> list[float]:
    """The amounts of all cart items (of the product) in the database."""
    items = CartItem.objects.order_by("pk")
    if product is not None:
        items = items.filter(product=product)
    return [item.amount for item in items]


def own_item(client: Client) -> CartItem:
    """The client's only cart item."""
    return CartItem.objects.get(cart__session=client.session.session_key)


@pytest.fixture
def anon(client: Client) -> Client:
    """An anonymous visitor whose requests may end in a server error, so a test can assert on the response."""
    client.raise_request_exception = False
    return client


class TestForgedAmountsWhenAdding:
    @pytest.mark.parametrize(
        "quantity, expected",
        [
            ("-5", 5),
            ("0", 1),
            ("-0", 1),
            ("2.7", 2),
            ("abc", 1),
            ("", 1),
            ("1e3", 1000),
        ],
    )
    def test_an_attacker_sending_a_forged_amount_gets_a_positive_whole_amount(self, anon, product, quantity, expected):
        add(anon, product, quantity=quantity)

        assert amounts() == [expected]

    def test_an_attacker_sending_no_amount_gets_one(self, anon, product):
        add(anon, product)

        assert amounts() == [1]

    @pytest.mark.parametrize("quantity", ["inf", "-inf", "nan", "1e400", "1e300"])
    def test_an_attacker_sending_an_infinite_amount_gets_no_server_error_and_no_item(self, anon, product, quantity):
        response = add(anon, product, quantity=quantity)

        assert response.status_code < 500
        assert all(amount != float("inf") for amount in amounts())

    def test_an_attacker_sending_a_huge_amount_gets_at_most_the_stock(self, anon, product):
        Product.objects.filter(pk=product.pk).update(manage_stock_amount=True, stock_amount=5)

        add(anon, product, quantity="99999999999999999999")

        assert amounts() == [5]


class TestForgedAmountsWhenRefreshing:
    @pytest.mark.parametrize("amount, expected", [("-3", [3]), ("abc", [1]), ("2.9", [2]), ("0", [])])
    def test_an_attacker_sending_a_forged_amount_gets_a_positive_whole_amount_or_no_item(
        self, anon, product, amount, expected
    ):
        add(anon, product)

        refresh(anon, **{f"amount-cart-item_{own_item(anon).pk}": amount})

        assert amounts() == expected

    @pytest.mark.parametrize("amount", ["inf", "nan", "1e300"])
    def test_an_attacker_sending_an_infinite_amount_gets_no_server_error(self, anon, product, amount):
        add(anon, product)

        response = refresh(anon, **{f"amount-cart-item_{own_item(anon).pk}": amount})

        assert response.status_code < 500
        assert amounts() == [1]

    def test_an_attacker_raising_the_amount_above_the_stock_gets_at_most_the_stock(self, anon, product):
        Product.objects.filter(pk=product.pk).update(manage_stock_amount=True, stock_amount=2)
        add(anon, product)

        refresh(anon, **{f"amount-cart-item_{own_item(anon).pk}": "50"})

        assert amounts() == [2]


class TestSomeoneElsesCart:
    def test_an_attacker_cannot_delete_an_item_of_another_session(self, anon, product, victim_item):
        add(anon, product)  # the attacker has a cart of their own

        response = anon.post(reverse("lfs_delete_cart_item", args=[victim_item.pk]))

        assert response.status_code == 404
        assert CartItem.objects.filter(pk=victim_item.pk, amount=3).exists()

    def test_an_attacker_without_a_cart_cannot_delete_an_item_of_another_session(self, anon, victim_item):
        response = anon.post(reverse("lfs_delete_cart_item", args=[victim_item.pk]))

        assert response.status_code == 404
        assert CartItem.objects.filter(pk=victim_item.pk).exists()

    @pytest.mark.parametrize("amount", ["0", "99"])
    def test_an_attacker_cannot_change_the_amount_of_an_item_of_another_session(
        self, anon, product, victim_item, amount
    ):
        add(anon, product)

        refresh(anon, **{f"amount-cart-item_{victim_item.pk}": amount})

        assert CartItem.objects.filter(pk=victim_item.pk, amount=3).exists()

    def test_an_attacker_without_a_cart_cannot_refresh_another_sessions_cart(self, anon, victim_item):
        response = refresh(anon, **{f"amount-cart-item_{victim_item.pk}": "0"})

        assert response.status_code == 404
        assert CartItem.objects.filter(pk=victim_item.pk, amount=3).exists()


class TestProductsNotForSale:
    @pytest.mark.parametrize(
        "change",
        [
            {"active": False},
            {"deliverable": False},
            {"manage_stock_amount": True, "stock_amount": 0},
        ],
        ids=["inactive", "not deliverable", "out of stock"],
    )
    def test_an_attacker_cannot_add_a_product_that_is_not_for_sale(self, anon, product, change):
        Product.objects.filter(pk=product.pk).update(**change)

        response = add(anon, product)

        assert response.status_code == 404
        assert not CartItem.objects.exists()

    @pytest.mark.parametrize(
        "change",
        [{"active": False}, {"deliverable": False}, {"manage_stock_amount": True, "stock_amount": 0}],
        ids=["inactive", "not deliverable", "out of stock"],
    )
    def test_an_attacker_cannot_add_a_product_that_is_not_for_sale_as_accessory(self, anon, product, tax, change):
        rake = Product.objects.create(name="Rake", slug="rake", price=5, tax=tax, active=True)
        Product.objects.filter(pk=rake.pk).update(**change)

        anon.post(reverse("lfs_add_accessory_to_cart", args=[rake.pk]), {"quantity": 1})
        add(anon, product, **{f"accessory-{rake.pk}": "on", f"quantity-{rake.pk}": 1})

        assert not CartItem.objects.filter(product=rake).exists()

    def test_an_attacker_cannot_add_a_variant_of_an_inactive_parent(self, anon, tax):
        parent = Product.objects.create(name="Hose", slug="hose", price=20, tax=tax, sub_type=PRODUCT_WITH_VARIANTS)
        variant = Product.objects.create(
            name="Hose 10m", slug="hose-10", price=20, tax=tax, active=True, sub_type=VARIANT, parent=parent
        )

        response = add(anon, variant)

        assert response.status_code == 404
        assert not CartItem.objects.exists()

    def test_an_attacker_cannot_put_the_parent_of_variants_into_the_cart(self, anon, tax):
        """The parent is no product a customer can buy; the product page sends a variant. A parent often has no
        price of its own (here 0), so buying it would get the goods for free."""
        parent = Product.objects.create(
            name="Hose", slug="hose", price=0, tax=tax, active=True, sub_type=PRODUCT_WITH_VARIANTS
        )
        Product.objects.create(
            name="Hose 10m", slug="hose-10", price=20, tax=tax, active=True, sub_type=VARIANT, parent=parent
        )

        add(anon, parent)

        assert not CartItem.objects.filter(product=parent).exists()

    def test_the_parent_of_variants_puts_its_default_variant_into_the_cart(self, anon, tax):
        """Like the parent's product page, which shows the default variant."""
        parent = Product.objects.create(
            name="Hose", slug="hose", price=0, tax=tax, active=True, sub_type=PRODUCT_WITH_VARIANTS
        )
        variant = Product.objects.create(
            name="Hose 10m", slug="hose-10", price=20, tax=tax, active=True, sub_type=VARIANT, parent=parent
        )

        add(anon, parent, quantity=2)

        assert amounts(variant) == [2]

    def test_the_parent_of_variants_without_an_active_variant_cannot_be_added(self, anon, tax):
        parent = Product.objects.create(
            name="Hose", slug="hose", price=0, tax=tax, active=True, sub_type=PRODUCT_WITH_VARIANTS
        )
        Product.objects.create(name="Hose 10m", slug="hose-10", price=20, tax=tax, sub_type=VARIANT, parent=parent)

        response = add(anon, parent)

        assert response.status_code == 404
        assert not CartItem.objects.exists()


class TestStockOfAccessories:
    @pytest.fixture
    def rake(self, product: Product, tax: Tax) -> Product:
        """An accessory of the product with only 2 in stock."""
        rake = Product.objects.create(
            name="Rake", slug="rake", price=5, tax=tax, active=True, manage_stock_amount=True, stock_amount=2
        )
        ProductAccessories.objects.create(product=product, accessory=rake, quantity=1)
        return rake

    def test_an_attacker_cannot_add_more_of_an_accessory_than_in_stock(self, anon, rake):
        anon.post(reverse("lfs_add_accessory_to_cart", args=[rake.pk]), {"quantity": 50})

        assert sum(amounts(rake)) <= 2

    def test_an_attacker_cannot_add_more_of_an_accessory_than_in_stock_with_the_product(self, anon, product, rake):
        response = add(anon, product, **{f"accessory-{rake.pk}": "on", f"quantity-{rake.pk}": 50})

        assert sum(amounts(rake)) <= 2
        assert "Rake" in " ".join(str(m) for m in get_messages(response.wsgi_request))

    def test_an_accessory_within_its_stock_is_added_with_the_chosen_amount(self, anon, product, rake):
        add(anon, product, **{f"accessory-{rake.pk}": "on", f"quantity-{rake.pk}": 2})

        assert amounts(rake) == [2]
        assert amounts(product) == [1]


class TestConfigurableProducts:
    @pytest.fixture
    def shirt(self, tax: Tax):
        """A configurable shirt (5) with a colour (Red costs 2 more) and a length in cm (50 to 80 in steps of 10).
        Another property, "Packaging", has an option "Without box" that lowers the price by 4; it belongs to a group
        of another product."""
        group = PropertyGroup.objects.create(name="Shirts")
        colour = Property.objects.create(name="colour", title="Colour", type=PROPERTY_SELECT_FIELD, configurable=True)
        length = Property.objects.create(
            name="length",
            title="Length",
            type=PROPERTY_NUMBER_FIELD,
            unit="cm",
            unit_min=50,
            unit_max=80,
            unit_step=10,
            configurable=True,
        )
        for prop in (colour, length):
            GroupsPropertiesRelation.objects.create(group=group, property=prop)
        shirt = Product.objects.create(
            name="Shirt", slug="shirt", price=5, tax=tax, active=True, sub_type=CONFIGURABLE_PRODUCT
        )
        group.products.set([shirt])
        red = PropertyOption.objects.create(property=colour, name="Red", price=2)
        packaging = Property.objects.create(
            name="packaging", title="Packaging", type=PROPERTY_SELECT_FIELD, configurable=True
        )
        without_box = PropertyOption.objects.create(property=packaging, name="Without box", price=-4)
        box_group = PropertyGroup.objects.create(name="Boxes")
        GroupsPropertiesRelation.objects.create(group=box_group, property=packaging)
        box_group.products.set(
            [
                Product.objects.create(
                    name="Box", slug="box", price=5, tax=tax, active=True, sub_type=CONFIGURABLE_PRODUCT
                )
            ]
        )
        return {
            "product": shirt,
            "group": group,
            "box_group": box_group,
            "colour": f"property-{group.pk}-{colour.pk}",
            "length": f"property-{group.pk}-{length.pk}",
            "red": red,
            "without_box": without_box,
        }

    def test_a_valid_choice_is_added_with_its_price(self, anon, request_, shirt):
        add(anon, shirt["product"], **{shirt["colour"]: shirt["red"].pk, shirt["length"]: "60"})

        item = CartItem.objects.get()
        assert item.get_product_price_gross(request_) == pytest.approx(7)

    def test_an_optional_select_property_can_be_left_unchosen(self, anon, request_, shirt):
        """The product page offers "---" for a select property that is not required."""
        add(anon, shirt["product"], **{shirt["colour"]: "---", shirt["length"]: "60"})

        item = CartItem.objects.get()
        assert item.get_product_price_gross(request_) == pytest.approx(5)

    def test_a_required_select_property_cannot_be_left_unchosen(self, anon, shirt):
        Property.objects.filter(name="colour").update(required=True)

        add(anon, shirt["product"], **{shirt["colour"]: "---", shirt["length"]: "60"})

        assert not CartItem.objects.exists()

    def test_an_option_of_another_property_in_a_stored_cart_item_does_not_change_the_price(self, request_, shirt):
        """A cart item stored before add_to_cart checked the options must not keep the foreign option's price."""
        item = CartItem.objects.create(cart=Cart.objects.create(session="old"), product=shirt["product"], amount=1)
        CartItemPropertyValue.objects.create(
            cart_item=item, property=shirt["red"].property, value=str(shirt["without_box"].pk)
        )

        assert item.get_product_price_gross(request_) == pytest.approx(5)

    @pytest.mark.parametrize("length", ["40", "90", "65", "-60", "inf", "nan", "sixty"])
    def test_an_attacker_cannot_add_a_number_outside_min_max_or_step(self, anon, shirt, length):
        add(anon, shirt["product"], **{shirt["colour"]: shirt["red"].pk, shirt["length"]: length})

        assert not CartItem.objects.exists()

    @pytest.mark.parametrize("value", ["999999", "99999999999999999999999", "Gold", "<b>x</b>"])
    def test_an_attacker_cannot_choose_a_value_that_is_no_option_of_the_property(self, anon, shirt, value):
        add(anon, shirt["product"], **{shirt["colour"]: value, shirt["length"]: "60"})

        assert not CartItemPropertyValue.objects.filter(value=value).exists()

    @pytest.mark.parametrize("value", ["²", "٣", "１"])
    def test_an_attacker_choosing_a_unicode_digit_gets_the_normal_error(self, anon, shirt, value):
        """str.isdigit() is true for these: "²" made the lookup fail with 500, the others were taken as option ids."""
        response = anon.post(
            reverse("lfs_add_to_cart"),
            {"action": "add-to-cart", "product_id": shirt["product"].pk, shirt["colour"]: value, shirt["length"]: "60"},
            headers={"Accept": "application/json"},
        )

        assert response.status_code == 422
        assert response.json()["errors"] == {shirt["colour"]: "Please choose a valid Colour."}
        assert not CartItem.objects.exists()

    def test_an_attacker_cannot_lower_the_price_with_the_option_of_another_property(self, anon, request_, shirt):
        add(anon, shirt["product"], **{shirt["colour"]: shirt["without_box"].pk, shirt["length"]: "60"})

        prices = [round(item.get_product_price_gross(request_), 2) for item in CartItem.objects.all()]
        assert prices in ([], [5.0])  # refused, or the foreign option ignored

    @pytest.mark.parametrize("group", ["box_group", "group", "local"])
    def test_an_attacker_cannot_lower_the_price_with_a_property_of_another_product(self, anon, request_, shirt, group):
        """The foreign property is sent with its own group, with the shirt's group, and as local property (group 0)."""
        group_id = 0 if group == "local" else shirt[group].pk
        packaging = shirt["without_box"].property
        add(
            anon,
            shirt["product"],
            **{
                shirt["colour"]: shirt["red"].pk,
                shirt["length"]: "60",
                f"property-{group_id}-{packaging.pk}": shirt["without_box"].pk,
            },
        )

        item = CartItem.objects.get()
        assert item.get_product_price_gross(request_) == pytest.approx(7)
        assert not item.properties.filter(property=packaging).exists()

    @pytest.mark.parametrize("key", ["property-1", "property-1-2-3", "property-"])
    def test_an_attacker_sending_a_malformed_property_field_gets_no_server_error(self, anon, request_, shirt, key):
        response = add(anon, shirt["product"], **{shirt["colour"]: shirt["red"].pk, shirt["length"]: "60", key: "1"})

        assert response.status_code == 302
        assert CartItem.objects.get().get_product_price_gross(request_) == pytest.approx(7)

    def test_a_property_of_another_product_in_a_stored_cart_item_does_not_change_the_price(self, request_, shirt):
        """A cart item stored before add_to_cart checked the properties must not keep the foreign property's price."""
        item = CartItem.objects.create(cart=Cart.objects.create(session="old"), product=shirt["product"], amount=1)
        CartItemPropertyValue.objects.create(
            cart_item=item, property=shirt["red"].property, property_group=shirt["group"], value=str(shirt["red"].pk)
        )
        CartItemPropertyValue.objects.create(
            cart_item=item,
            property=shirt["without_box"].property,
            property_group=shirt["box_group"],
            value=str(shirt["without_box"].pk),
        )

        assert item.get_product_price_gross(request_) == pytest.approx(7)


class TestForgedPrices:
    PRICE_FIELDS = {
        "price": "0.01",
        "price_gross": "0.01",
        "price_net": "0.01",
        "product_price_gross": "0.01",
        "discount": "99",
        "total": "0",
        "tax": "0",
    }

    def test_an_attacker_cannot_set_the_price_when_adding(self, anon, request_, product):
        add(anon, product, quantity=2, **self.PRICE_FIELDS)

        cart = Cart.objects.get()
        assert cart.get_price_gross(request_) == pytest.approx(200)
        assert Product.objects.get(pk=product.pk).price == 100

    def test_an_attacker_cannot_set_the_price_when_refreshing(self, anon, request_, product):
        add(anon, product)

        response = refresh(anon, **{f"amount-cart-item_{own_item(anon).pk}": "3"}, **self.PRICE_FIELDS)

        assert Cart.objects.get().get_price_gross(request_) == pytest.approx(300)
        assert "300" in response.json()["html"]
