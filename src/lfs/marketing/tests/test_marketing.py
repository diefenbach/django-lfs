"""Marketing: the product sales counted from orders, the topsellers of the shop and of a category (by sales, with
the products the shop owner placed explicitly), and the closed orders due for a rating mail."""

from datetime import timedelta

import pytest
from django.utils import timezone

from lfs.addresses.models import Address
from lfs.catalog.models import Category, Product
from lfs.catalog.settings import PRODUCT_WITH_VARIANTS, VARIANT
from lfs.marketing.models import OrderRatingMail, ProductSales, Topseller
from lfs.marketing.utils import (
    calculate_product_sales,
    get_orders,
    get_orders_due_for_rating_mail,
    get_orders_waiting_for_rating_mail,
    get_topseller,
    get_topseller_for_category,
)
from lfs.order.models import Order, OrderItem
from lfs.order.settings import CLOSED, PAID, SENT, SUBMITTED

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("shop")]


def order(**fields):
    return Order.objects.create(
        invoice_address=Address.objects.create(), shipping_address=Address.objects.create(), **fields
    )


def sell(product, amount):
    OrderItem.objects.create(order=order(), product=product, product_amount=amount)


def product(name, **fields):
    fields.setdefault("active", True)
    return Product.objects.create(name=name, slug=name.lower().replace(" ", "-"), **fields)


@pytest.fixture
def garden():
    """Garden with the subcategories Tools (spade sold 3 times, rake 1) and Plants (rose 5, tulip 2)."""
    garden = Category.objects.create(name="Garden", slug="garden")
    tools = Category.objects.create(name="Tools", slug="tools", parent=garden)
    plants = Category.objects.create(name="Plants", slug="plants", parent=garden)
    for category, name, sales in ((tools, "Spade", 3), (tools, "Rake", 1), (plants, "Rose", 5), (plants, "Tulip", 2)):
        p = product(name)
        category.products.add(p)
        ProductSales.objects.create(product=p, sales=sales)
    return garden


def names(products):
    return [p.name for p in products]


class TestProductSales:
    def test_sales_are_summed_per_product_and_variants_count_for_their_product(self):
        spade = product("Spade")
        shirt = product("Shirt", sub_type=PRODUCT_WITH_VARIANTS)
        red = product("Shirt red", sub_type=VARIANT, parent=shirt)
        sell(spade, 2)
        sell(spade, 3)
        sell(red, 4)
        OrderItem.objects.create(order=order(), product=None, product_name="Deleted", product_amount=9)
        ProductSales.objects.create(product=product("Old"), sales=99)

        calculate_product_sales()

        assert dict(ProductSales.objects.values_list("product__name", "sales")) == {"Spade": 5, "Shirt": 4}


def closed(days_ago: float, state: int = CLOSED, **fields) -> Order:
    o = order(state=state, **fields)
    Order.objects.filter(pk=o.pk).update(state_modified=timezone.now() - timedelta(days=days_ago))
    return o


def test_orders_closed_for_two_weeks_are_due_for_a_rating_mail():
    due = closed(15)
    closed(13)
    late_but_open = order(state=SUBMITTED)
    Order.objects.filter(pk=late_but_open.pk).update(state_modified=timezone.now() - timedelta(days=15))

    assert list(get_orders()) == [due]


def test_the_shop_sets_the_delay_and_the_maximum_age_of_a_due_order(shop):
    shop.rating_mail_delay = 3
    shop.rating_mail_max_age = 10
    shop.save()
    due = closed(4)
    closed(2)  # inside the delay
    closed(11)  # too old: never mailed

    assert list(get_orders()) == [due]


def test_only_closed_orders_are_due_by_default():
    due = closed(15)
    closed(15, state=SENT)

    assert list(get_orders()) == [due]


def test_the_shop_chooses_the_states_whose_orders_get_a_rating_mail(shop):
    """A shop whose orders stay "sent" asks its customers too; the delay counts from the last change of state."""
    shop.rating_mail_states = [SENT, CLOSED]
    shop.save()
    sent = closed(16, state=SENT)
    done = closed(15)
    closed(15, state=PAID)
    soon = closed(10, state=SENT)  # inside the delay

    assert list(get_orders_due_for_rating_mail()) == [done, sent]  # the newest order first
    assert list(get_orders_waiting_for_rating_mail()) == [sent, done, soon]  # the earliest due first


def test_no_state_chosen_means_no_rating_mails(shop):
    shop.rating_mail_states = []
    shop.save()
    closed(15)
    closed(5)

    assert list(get_orders_due_for_rating_mail()) == []
    assert list(get_orders_waiting_for_rating_mail()) == []


def test_waiting_orders_include_those_inside_the_delay_with_the_day_they_become_due():
    mailed = closed(20)
    OrderRatingMail.objects.create(order=mailed)
    due = closed(20)
    soon = closed(10)
    closed(61)  # too old
    order(state=SUBMITTED)

    waiting = list(get_orders_waiting_for_rating_mail())

    assert waiting == [due, soon]  # the earliest due first
    soon.refresh_from_db()
    assert waiting[1].rating_mail_due == soon.state_modified + timedelta(days=14)
    assert list(get_orders_due_for_rating_mail()) == [due]


class TestTopseller:
    def test_the_explicit_active_topsellers_by_position_up_to_the_limit(self):
        for name, position in (("Lamp", 2), ("Chair", 1), ("Table", 3)):
            Topseller.objects.create(product=product(name), position=position)
        Topseller.objects.create(product=product("Hidden", active=False), position=4)

        assert names(get_topseller()) == ["Chair", "Lamp", "Table"]
        assert names(get_topseller(limit=2)) == ["Chair", "Lamp"]


class TestTopsellerForCategory:
    def test_the_best_selling_products_of_the_category_and_its_subcategories(self, garden):
        tools = Category.objects.get(slug="tools")

        assert names(get_topseller_for_category(garden, limit=3)) == ["Rose", "Spade", "Tulip"]
        assert names(get_topseller_for_category(tools, limit=5)) == ["Spade", "Rake"]

    def test_the_limit_holds_also_when_cached(self, garden):
        get_topseller_for_category(garden, limit=5)

        assert names(get_topseller_for_category(garden, limit=2)) == ["Rose", "Spade"]

    def test_a_larger_limit_than_the_cached_one_lists_more(self, garden):
        get_topseller_for_category(garden, limit=2)

        assert names(get_topseller_for_category(garden, limit=3)) == ["Rose", "Spade", "Tulip"]

    def test_an_explicit_topseller_of_the_category_is_placed_at_its_position(self, garden):
        lily = product("Lily")
        Category.objects.get(slug="plants").products.add(lily)
        Topseller.objects.create(product=lily, position=2)
        Topseller.objects.create(product=product("Elsewhere"), position=1)

        assert names(get_topseller_for_category(garden, limit=3)) == ["Rose", "Lily", "Spade"]

    def test_an_explicit_topseller_that_sells_well_anyway_is_listed_once(self, garden):
        Topseller.objects.create(product=Product.objects.get(name="Spade"), position=1)

        assert names(get_topseller_for_category(garden, limit=3)) == ["Spade", "Rose", "Tulip"]

    def test_inactive_products_are_left_out(self, garden):
        Product.objects.filter(name="Rose").update(active=False)

        assert names(get_topseller_for_category(garden, limit=2)) == ["Spade", "Tulip"]

    def test_a_product_in_two_subcategories_is_listed_once(self, garden):
        Category.objects.get(slug="tools").products.add(Product.objects.get(name="Rose"))

        assert names(get_topseller_for_category(garden, limit=3)) == ["Rose", "Spade", "Tulip"]
