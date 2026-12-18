"""The template tags and filters of lfs_tags that the themes use, rendered from templates where they put values into
the context, otherwise called with real products, carts and orders."""

from decimal import Decimal

import pytest
from django import forms
from django.template import Context, Template, TemplateSyntaxError
from django.utils import translation

from lfs.addresses.models import Address
from lfs.cart.models import Cart, CartItem
from lfs.catalog.models import Category, DeliveryTime, Product
from lfs.catalog.settings import (
    CATEGORY_VARIANT_CHEAPEST_PRICES,
    CHOICES_YES,
    DELIVERY_TIME_UNIT_DAYS,
    PRODUCT_WITH_VARIANTS,
    VARIANT,
)
from lfs.core.models import Action, ActionGroup, Country
from lfs.core.templatetags import lfs_tags
from lfs.manufacturer.models import Manufacturer
from lfs.order.models import Order
from lfs.order.settings import PAID, SUBMITTED
from lfs.page.models import Page
from lfs.payment.models import PaymentMethod
from lfs.plugins import PaymentMethodProcessor

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("shop")]


class PayLinkProcessor(PaymentMethodProcessor):
    """A payment method whose orders are paid at a fixed external link."""

    def get_pay_link(self):
        return "https://pay.example/"


def render(source, **context):
    return Template("{% load lfs_tags %}" + source).render(Context(context))


@pytest.fixture
def clothes():
    """Clothes > Shirts, with a shirt in Shirts."""
    clothes = Category.objects.create(name="Clothes", slug="clothes")
    shirts = Category.objects.create(name="Shirts", slug="shirts", parent=clothes)
    shirt = Product.objects.create(name="Shirt", slug="shirt", price=10, active=True)
    shirts.products.add(shirt)
    return clothes, shirts, shirt


class TestFilters:
    @pytest.mark.parametrize(
        "value, expected",
        [
            (0.0, "0.00 EUR"),
            (-1.0, "-1.00 EUR"),
            (0.125, "0.13 EUR"),
            (999.99, "999.99 EUR"),
            (1234.5, "1,234.50 EUR"),
            (-1234567.891, "-1,234,567.89 EUR"),
            (None, "0.00 EUR"),
            ("abc", "0.00 EUR"),
        ],
    )
    def test_currency_rounds_half_up_and_appends_the_currency(self, settings, value, expected):
        settings.LFS_CURRENCY = "EUR"
        with translation.override("en"):
            assert lfs_tags.currency(value) == expected

    @pytest.mark.parametrize(
        "value, expected",
        [
            (Decimal("881.29"), "881.29 EUR"),
            (Decimal("881.285"), "881.29 EUR"),
            (Decimal("-3.5"), "-3.50 EUR"),
            # Floats lose their noise first: 0.05 x 10 x 1.19 is 0.595, not the 0.59499... a float holds.
            (0.05 * 10 * 1.19, "0.60 EUR"),
            (881.2849999999999, "881.29 EUR"),
        ],
    )
    def test_currency_shows_decimals_and_floats_rounded_half_up_to_cents(self, settings, value, expected):
        settings.LFS_CURRENCY = "EUR"
        with translation.override("en"):
            assert lfs_tags.currency(value) == expected

    def test_currency_uses_the_decimal_separator_of_the_language(self, settings):
        settings.LFS_CURRENCY = "EUR"
        with translation.override("de"):
            assert lfs_tags.currency(1.5) == "1,50 EUR"

    @pytest.mark.parametrize(
        "value, expected",
        [(1021.96, "1.021,96 EUR"), (-1021.96, "-1.021,96 EUR"), (999.99, "999,99 EUR"), (None, "0,00 EUR")],
    )
    def test_currency_groups_thousands_in_the_language_of_the_shop(self, settings, value, expected):
        settings.LFS_CURRENCY = "EUR"
        with translation.override("de"):
            assert render("{{ value|currency }}", value=value) == expected

    def test_currency_leaves_thousands_ungrouped_when_asked(self, settings):
        settings.LFS_CURRENCY = "EUR"
        with translation.override("de"):
            assert lfs_tags.currency(1021.96, grouping=False) == "1021,96 EUR"

    def test_decimal_l10n_rounds_to_the_given_digits_and_localizes(self):
        with translation.override("de"):
            assert render("{{ value|decimal_l10n }}", value=2.125) == "2,13"
            assert render("{{ value|decimal_l10n:1 }}", value=2.5) == "2,5"
            assert render("{{ value|decimal_l10n:0 }}", value=2.5) == "3"

    def test_decimal_l10n_rounds_decimals_and_floats_without_their_noise(self):
        with translation.override("de"):
            assert render("{{ value|decimal_l10n }}", value=Decimal("0.595")) == "0,60"
            assert render("{{ value|decimal_l10n }}", value=0.05 * 10 * 1.19) == "0,60"
            assert render("{{ value|decimal_l10n:3 }}", value=Decimal("2.145624")) == "2,146"

    def test_decimal_l10n_leaves_a_value_that_is_no_number(self):
        assert lfs_tags.decimal_l10n("n/a") == "n/a"

    @pytest.mark.parametrize(
        "value, expected",
        [
            (1.0, "1"),
            ("2.0", "2"),
            (10.0, "10"),
            (2.5, "2.5"),
            (1.05, "1.05"),
            (3, "3"),
            # Quantities from the database have six decimal places.
            (Decimal("2.500000"), "2.5"),
            (Decimal("100.000000"), "100"),
            (Decimal("2.145624"), "2.145624"),
        ],
    )
    def test_quantity_drops_only_zero_decimal_places(self, value, expected):
        assert render("{{ value|quantity }}", value=value) == expected

    def test_multiply_and_replace_comma(self):
        assert render("{{ 4|multiply:20 }}") == "80"
        assert render("{{ value|replace_comma }}", value="1,5") == "1.5"

    def test_packages_are_rounded_up_to_whole_packing_units(self, request_):
        product = Product.objects.create(name="Tiles", slug="tiles", price=1, packing_unit=2.5)
        cart = Cart.objects.create(session="visitor")

        assert lfs_tags.packages(CartItem(cart=cart, product=product, amount=5)) == 2
        assert lfs_tags.packages(CartItem(cart=cart, product=product, amount=6)) == 3
        assert lfs_tags.packages(CartItem(cart=cart, product=product, amount="6,0")) == 3

    def test_packages_are_zero_without_packing_unit(self, request_):
        product = Product.objects.create(name="Shirt", slug="shirt", price=1)
        cart = Cart.objects.create(session="visitor")

        assert lfs_tags.packages(CartItem(cart=cart, product=product, amount=5)) == 0

    def test_clean_amount_follows_the_products_quantity_field(self):
        product = Product.objects.create(name="Shirt", slug="shirt", price=1)

        assert render("{{ amount|clean_amount:product }}", amount="2.7", product=product) == "2"

    def test_price_filters_return_the_matching_price(self, request_):
        product = Product.objects.create(
            name="Shirt",
            slug="shirt",
            price=10,
            for_sale=True,
            for_sale_price=8,
            active_base_price=CHOICES_YES,
            base_price_amount=0.5,
        )

        assert lfs_tags.get_price(product, request_) == 8
        assert lfs_tags.get_price_gross(product, request_) == 8
        assert lfs_tags.get_standard_price(product, request_) == 10
        assert lfs_tags.get_for_sale_price(product, request_) == 8
        assert lfs_tags.get_base_price_gross(product, request_) == 16

        product.for_sale = False
        assert lfs_tags.get_price(product, request_) == 10
        assert lfs_tags.get_for_sale_price(product, request_) == 8


class TestPayLink:
    @pytest.fixture
    def order(self, request_):
        payment_method = PaymentMethod.objects.create(
            name="Test", module="lfs.core.tests.test_lfs_tags.PayLinkProcessor"
        )
        address = Address.objects.create(country=Country.objects.get(code="de"))
        return Order.objects.create(
            payment_method=payment_method, invoice_address=address, shipping_address=address, state=SUBMITTED
        )

    def test_an_order_that_can_be_paid_shows_its_pay_link(self, order, request_):
        assert render("{{ order|get_pay_link:request }}", order=order, request=request_) == "https://pay.example/"

    def test_a_paid_order_shows_no_pay_link(self, order, request_):
        order.state = PAID
        order.save()

        assert render("{{ order|get_pay_link:request }}", order=order, request=request_) == ""


class TestCategoryProductPrices:
    def test_a_product_gets_its_own_prices(self, request_):
        product = Product.objects.create(name="Shirt", slug="shirt", price=10, for_sale=True, for_sale_price=8)

        output = render(
            "{% category_product_prices_gross product.id %}"
            "{{ price }}|{{ price_starting_from }}|{{ standard_price }}|{{ base_packing_price|default:'-' }}",
            product=product,
            request=request_,
        )

        assert output == "8.00|False|10.00|-"

    def test_a_product_not_for_sale_has_no_standard_price(self, request_):
        product = Product.objects.create(name="Shirt", slug="shirt", price=10)

        output = render(
            "{% category_product_prices_gross product.id %}{{ price }}|{{ standard_price|default:'-' }}",
            product=product,
            request=request_,
        )

        assert output == "10.00|-"

    def test_a_product_without_variants_gets_its_own_prices_with_cheapest_prices(self, request_):
        """Bug: a product without variants whose category variant is ``Cheapest prices`` (new products start with it,
        and a product switched from "with variants" to standard keeps it) showed the cheapest price of its variants:
        0, as it has none."""
        product = Product.objects.create(
            name="Shirt", slug="shirt", price=10, category_variant=CATEGORY_VARIANT_CHEAPEST_PRICES
        )

        output = render(
            "{% category_product_prices_gross product.id %}{{ price }}|{{ price_starting_from }}",
            product=product,
            request=request_,
        )

        assert output == "10.00|False"

    def test_with_cheapest_prices_a_variant_shows_the_cheapest_variant_starting_from(self, request_):
        parent = Product.objects.create(
            name="Shirt",
            slug="shirt",
            price=10,
            sub_type=PRODUCT_WITH_VARIANTS,
            category_variant=CATEGORY_VARIANT_CHEAPEST_PRICES,
        )
        cheap = Product.objects.create(
            name="S", slug="shirt-s", parent=parent, sub_type=VARIANT, active=True, active_price=True, price=7
        )
        Product.objects.create(
            name="L", slug="shirt-l", parent=parent, sub_type=VARIANT, active=True, active_price=True, price=12
        )

        output = render(
            "{% category_product_prices_gross product.id %}{{ price }}|{{ price_starting_from }}",
            product=cheap,
            request=request_,
        )

        assert output == "7.00|True"

    def test_an_active_packing_unit_adds_the_packing_price(self, request_):
        product = Product.objects.create(
            name="Tiles", slug="tiles", price=10, active_packing_unit=CHOICES_YES, packing_unit=2
        )

        output = render(
            "{% category_product_prices_gross product.id %}{{ base_packing_price }}", product=product, request=request_
        )

        assert output == "20.00"

    def test_the_tag_needs_the_product_id(self):
        with pytest.raises(TemplateSyntaxError):
            render("{% category_product_prices_gross %}")


class TestBreadcrumbs:
    def names(self, result):
        return [str(o["name"]) for o in result["objects"]]

    def test_a_category_lists_its_parents(self, clothes, request_):
        _, shirts, _ = clothes

        result = lfs_tags.breadcrumbs({"request": request_}, shirts)

        assert self.names(result) == ["Clothes", "Shirts"]
        assert result["objects"][0]["url"] == "/category-clothes/"

    def test_the_current_page_follows_a_category_and_is_not_kept_for_the_next_call(self, clothes, request_):
        _, shirts, _ = clothes

        first = lfs_tags.breadcrumbs({"request": request_}, shirts, "Page 2")
        second = lfs_tags.breadcrumbs({"request": request_}, shirts)

        assert self.names(first) == ["Clothes", "Shirts", "Page 2"]
        assert self.names(second) == ["Clothes", "Shirts"]

    def test_a_product_lists_its_category_and_the_current_page(self, clothes, request_):
        *_, shirt = clothes

        assert self.names(lfs_tags.breadcrumbs({"request": request_}, shirt)) == ["Clothes", "Shirts", "Shirt"]
        assert self.names(lfs_tags.breadcrumbs({"request": request_}, shirt, "Add Review")) == [
            "Clothes",
            "Shirts",
            "Shirt",
            "Add Review",
        ]

    def test_a_product_visited_from_its_manufacturer_lists_the_manufacturer(self, clothes, request_):
        *_, shirt = clothes
        maker = Manufacturer.objects.create(name="Maker", slug="maker")
        shirt.manufacturer = maker
        shirt.save()
        request_.session["last_manufacturer"] = maker.id

        with translation.override("en"):
            result = lfs_tags.breadcrumbs({"request": request_}, shirt)

        assert self.names(result) == ["Manufacturers", "Maker", "Shirt"]

    def test_pages_manufacturers_and_texts(self, request_):
        page = Page.objects.create(title="Imprint", slug="imprint")
        maker = Manufacturer.objects.create(name="Maker", slug="maker")

        with translation.override("en"):
            assert self.names(lfs_tags.breadcrumbs({"request": request_}, page)) == ["Information", "Imprint"]
            assert self.names(lfs_tags.breadcrumbs({"request": request_}, maker)) == ["Manufacturers", "Maker"]
        assert self.names(lfs_tags.breadcrumbs({"request": request_}, "Search results")) == ["Search results"]


class TestOtherTags:
    def test_actions_puts_the_active_actions_of_a_group_into_the_context(self):
        footer = ActionGroup.objects.create(name="Footer")
        Action.objects.create(group=footer, title="Imprint", link="/imprint", active=True)
        Action.objects.create(group=footer, title="Hidden", link="/hidden", active=False)

        output = render("{% actions Footer %}{% for a in actions %}{{ a.title }},{% endfor %}")

        assert output == "Imprint,"

    def test_actions_needs_the_group_name(self):
        with pytest.raises(TemplateSyntaxError):
            render("{% actions %}")

    def test_shipping_tells_whether_the_product_is_deliverable_and_when(self, request_):
        delivery_time = DeliveryTime.objects.create(min=1, max=2, unit=DELIVERY_TIME_UNIT_DAYS)
        product = Product.objects.create(
            name="Shirt", slug="shirt", price=1, manual_delivery_time=True, delivery_time=delivery_time
        )

        result = lfs_tags.shipping({"request": request_}, product)
        assert result["deliverable"] is True
        assert (result["delivery_time"].min, result["delivery_time"].max) == (1, 2)

        product.deliverable = False
        assert lfs_tags.shipping({"request": request_}, product)["deliverable"] is False

    def test_sorting_offers_the_sort_options_and_the_current_one(self, request_):
        request_.session["sorting"] = "-name"

        result = lfs_tags.sorting({"request": request_})

        assert result["current"] == "-name"
        assert [o["default"] for o in result["sort_options"]] == [
            "effective_price",
            "-effective_price",
            "name",
            "-name",
        ]

    def test_category_tree_children_marks_the_current_category(self, clothes, request_):
        clothes_, shirts, _ = clothes
        request_.path = shirts.get_absolute_url()
        entry = {"category": shirts, "children": []}

        assert lfs_tags.category_tree_children({"request": request_}, entry)["is_current"] is True
        request_.path = clothes_.get_absolute_url()
        assert lfs_tags.category_tree_children({"request": request_}, entry)["is_current"] is False

    def test_render_address_renders_the_address_of_the_given_type(self, request_):
        address = Address.objects.create(firstname="Jane", lastname="Doe", country=Country.objects.get(code="de"))

        output = render("{% render_address address 'invoice' %}", address=address, request=request_)

        assert "Jane" in output and "Doe" in output

    def test_category_tree_expands_the_current_categories(self, clothes, request_):
        clothes_, shirts, _ = clothes
        Category.objects.filter(pk=clothes_.pk).update(level=1)
        Category.objects.filter(pk=shirts.pk).update(level=2)
        Category.objects.create(name="Shoes", slug="shoes", level=1, position=2000)

        result = lfs_tags.category_tree({"request": request_, "current_object": shirts})

        assert [(e["category"].name, e["is_current"]) for e in result["category_tree"]] == [
            ("Clothes", True),
            ("Shoes", False),
        ]
        assert [e["category"].name for e in result["category_tree"][0]["children"]] == ["Shirts"]

    def test_lfs_form_renders_a_form_or_single_fields(self):
        class ContactForm(forms.Form):
            name = forms.CharField()

        form = ContactForm()

        whole = lfs_tags.lfs_form(Context({}), form)
        assert whole["lfs_form"] is form and whole["lfs_form_is_form"] is True
        single = lfs_tags.lfs_form(Context({}), form["name"])
        assert [f.name for f in single["lfs_form"]] == ["name"] and single["lfs_form_is_form"] is False


class TestTopCategories:
    """``{% top_categories as categories %}`` gives a theme the top-level categories of the menu, e.g. for tiles."""

    TILES = (
        "{% top_categories as categories %}"
        "{% for c in categories %}[{{ c.name }}|{{ c.url }}|{{ c.image|default:'-' }}]{% endfor %}"
    )

    def test_lists_the_top_level_categories_of_the_menu_in_their_order(self):
        fences = Category.objects.create(name="Fences", slug="fences", position=20, image="images/fence.jpg")
        Category.objects.create(name="Slats", slug="slats", parent=fences)
        Category.objects.create(name="Boards", slug="boards", position=10)
        Category.objects.create(name="Internal", slug="internal", position=5, exclude_from_navigation=True)

        assert render(self.TILES) == (
            "[Boards|/category-boards/|-][Fences|/category-fences/|/media/images/fence.60x60.jpg]"
        )

    def test_takes_them_from_the_cached_menu_without_queries(self, django_assert_num_queries):
        Category.objects.create(name="Boards", slug="boards")
        render(self.TILES)

        with django_assert_num_queries(0):
            assert render(self.TILES) == "[Boards|/category-boards/|-]"
