"""The lists of the management follow one set of rules, tested through real requests as a shop manager: every main
list can be ordered by clicking its column headers (a second click reverses), the filters offer "All" and name what
they filter by, the order list shows the total and finds an order by its number, the cart list finds a cart by its
customer's name, a click on a row opens the entry, rows offer no delete (that is on the entry's page), and icon-only
buttons have a label for screen readers."""

import datetime
import re
from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal

import pytest
from django.contrib.auth.models import User
from django.urls import reverse
from django.utils import timezone
from reviews.models import Review

from lfs.addresses.models import Address
from lfs.cart.models import Cart
from lfs.catalog.models import BackInStockSubscription, Product
from lfs.customer.models import Customer
from lfs.marketing.models import OrderRatingMail
from lfs.order.models import Order

pytestmark = pytest.mark.django_db


def orders(*names: str) -> None:
    """Orders whose price and number follow the order of ``names``, made in reverse, so that the newest is first."""
    address = Address.objects.create()
    for i, name in reversed(list(enumerate(names))):
        Order.objects.create(
            invoice_address=address,
            shipping_address=address,
            customer_lastname=name,
            number=f"10{i}",
            price=Decimal(i + 1),
        )


def carts(*names: str) -> None:
    for name in reversed(names):
        user = User.objects.create_user(name, first_name=name)
        Cart.objects.create(user=user)


def products(*names: str) -> None:
    for name in reversed(names):
        Product.objects.create(name=name, slug=name.lower())


def subscriptions(*names: str) -> None:
    lamp, _ = Product.objects.get_or_create(slug="lamp", defaults={"name": "Lamp"})
    for name in reversed(names):
        BackInStockSubscription.objects.create(product=lamp, email=f"{name.lower()}@example.com")


def sent_mails(*names: str) -> None:
    address = Address.objects.create()
    for i, name in reversed(list(enumerate(names))):
        order = Order.objects.create(
            invoice_address=address, shipping_address=address, customer_lastname=name, price=Decimal(i + 1)
        )
        OrderRatingMail.objects.create(order=order)


def customers(*names: str) -> None:
    for name in reversed(names):
        user = User.objects.create_user(f"customer-{name}", email=f"{name.lower()}@example.com")
        Customer.objects.create(user=user)


def reviews(*names: str) -> None:
    lamp, _ = Product.objects.get_or_create(slug="lamp", defaults={"name": "Lamp"})
    for name in reversed(names):
        Review.objects.create(content=lamp, user_name=name, score=4)


@dataclass
class SortableList:
    """A main list: ``create`` makes entries named in ascending order of ``column``; ``query`` opens the right tab."""

    name: str
    list_url_name: str
    ordering_url_name: str
    column: str
    create: Callable[..., None]
    query: str = ""


SORTABLE_LISTS = [
    SortableList("orders", "lfs_manage_orders", "lfs_manage_set_order_ordering", "price", orders),
    SortableList("carts", "lfs_manage_carts", "lfs_manage_set_cart_ordering", "id", carts),
    SortableList("products", "lfs_manage_products_list", "lfs_manage_set_product_ordering", "name", products),
    SortableList(
        "back-in-stock", "lfs_manage_back_in_stock", "lfs_manage_set_back_in_stock_ordering", "email", subscriptions
    ),
    SortableList(
        "sent rating mails",
        "lfs_manage_rating_mails",
        "lfs_manage_set_rating_mail_ordering",
        "price",
        sent_mails,
        "?tab=sent",
    ),
    SortableList("customers", "lfs_manage_customers", "lfs_set_customer_ordering", "email", customers),
    SortableList("reviews", "lfs_manage_reviews", "lfs_set_review_ordering", "user_name", reviews),
]


def shown(html: str, *names: str) -> list[str]:
    """The ``names`` in the order the page shows them."""
    return sorted(names, key=lambda name: html.lower().index(name.lower()))


@pytest.mark.parametrize("lst", SORTABLE_LISTS, ids=lambda lst: lst.name)
class TestSortableHeaders:
    def test_the_newest_entry_comes_first(self, manager, lst):
        lst.create("Anna", "Bert")  # Bert is made first, Anna last

        html = manager.get(reverse(lst.list_url_name) + lst.query).content.decode()

        assert shown(html, "Anna", "Bert") == ["Anna", "Bert"]

    def test_the_header_orders_by_its_column_and_a_second_click_reverses(self, manager, lst):
        lst.create("Anna", "Bert")
        url = reverse(lst.list_url_name) + lst.query
        header = reverse(lst.ordering_url_name, kwargs={"ordering": lst.column})

        html = manager.get(url).content.decode()
        assert f'href="{header}' in html

        redirect = manager.get(header)
        ascending = manager.get(url).content.decode()
        manager.get(header)
        descending = manager.get(url).content.decode()

        assert redirect.url == url
        if lst.column == "id":  # Anna is the newest, with the highest id
            assert shown(ascending, "Anna", "Bert") == ["Bert", "Anna"]
            assert shown(descending, "Anna", "Bert") == ["Anna", "Bert"]
        else:
            assert shown(ascending, "Anna", "Bert") == ["Anna", "Bert"]
            assert shown(descending, "Anna", "Bert") == ["Bert", "Anna"]
        assert 'aria-sort="descending"' in descending

    def test_an_unknown_column_changes_nothing(self, manager, lst):
        lst.create("Anna", "Bert")

        manager.get(reverse(lst.ordering_url_name, kwargs={"ordering": "no_such_field"}))
        html = manager.get(reverse(lst.list_url_name) + lst.query).content.decode()

        assert shown(html, "Anna", "Bert") == ["Anna", "Bert"]


class TestOrderList:
    def test_shows_the_total_of_each_order(self, manager, settings):
        settings.LANGUAGE_CODE = "de"
        orders("Anna")

        html = manager.get(reverse("lfs_manage_orders")).content.decode()

        header = re.sub(r"<[^>]+>|\s+", " ", html[html.index("<thead") : html.index("</thead>")])
        assert "Summe" in header.split()
        assert "1,00 EUR" in html

    def test_finds_an_order_by_its_number(self, manager):
        orders("Anna", "Bert")

        manager.post(reverse("lfs_manage_set_order_filter"), {"name": "101"})
        html = manager.get(reverse("lfs_manage_orders")).content.decode()

        assert "Bert" in html
        assert "Anna" not in html

    def test_still_finds_an_order_by_the_customers_name(self, manager):
        orders("Anna", "Bert")

        manager.post(reverse("lfs_manage_set_order_filter"), {"name": "ann"})
        html = manager.get(reverse("lfs_manage_orders")).content.decode()

        assert "Anna" in html
        assert "Bert" not in html


class TestCartList:
    def test_finds_a_cart_by_its_customers_name(self, manager):
        carts("Anna", "Bert")

        manager.post(reverse("lfs_manage_apply_cart_filters_list"), {"name": "bert"})
        html = manager.get(reverse("lfs_manage_carts")).content.decode()

        assert "Bert" in html
        assert "Anna" not in html


LIST_PAGES = {
    "orders": "lfs_manage_orders",
    "customers": "lfs_manage_customers",
    "carts": "lfs_manage_carts",
    "reviews": "lfs_manage_reviews",
    "products": "lfs_manage_products_list",
    "back-in-stock": "lfs_manage_back_in_stock",
}


# The lists whose filter has selects (the others filter by name and days only).
WITH_SELECTS = ["lfs_manage_orders", "lfs_manage_reviews", "lfs_manage_products_list", "lfs_manage_back_in_stock"]


class TestFilters:
    @pytest.mark.parametrize("url_name", WITH_SELECTS)
    def test_every_filter_select_starts_with_all(self, manager, settings, url_name):
        settings.LANGUAGE_CODE = "de"

        html = manager.get(reverse(url_name)).content.decode()

        selects = re.findall(r"<select[^>]*>(.*?)</select>", html.split("<main")[0], re.S)
        firsts = [re.search(r"<option[^>]*>([^<]*)</option>", s).group(1).strip() for s in selects]
        assert firsts and set(firsts) == {"Alle"}

    @pytest.mark.parametrize("url_name", LIST_PAGES.values(), ids=LIST_PAGES.keys())
    def test_every_filter_field_has_a_label(self, manager, url_name):
        html = manager.get(reverse(url_name)).content.decode()

        sidebar = html.split("<main")[0]
        fields = re.findall(r"<(?:input|select)\b(?![^>]*type=\"(?:hidden|submit)\")[^>]*>", sidebar)
        for field in fields:
            field_id = re.search(r'id="([^"]+)"', field)
            labelled = "aria-label=" in field or (field_id and f'for="{field_id.group(1)}"' in sidebar)
            assert labelled, field


@pytest.mark.parametrize("url_name", ["lfs_manage_orders", "lfs_manage_customers", "lfs_manage_reviews"])
def test_the_name_filter_says_what_it_filters_by(manager, settings, url_name):
    settings.LANGUAGE_CODE = "de"

    html = manager.get(reverse(url_name)).content.decode()

    placeholder = re.search(r'<input[^>]*name="name"[^>]*placeholder="([^"]*)"', html).group(1)
    assert placeholder.startswith("Nach Name") and placeholder.endswith("filtern …")


class TestRows:
    def make_all(self) -> None:
        orders("Anna")
        carts("Anna")
        products("Anna")
        reviews("Anna")
        customers("Anna")

    @pytest.mark.parametrize("url_name", LIST_PAGES.values(), ids=LIST_PAGES.keys())
    def test_icon_only_buttons_have_a_label(self, manager, url_name):
        self.make_all()
        subscriptions("Anna")

        html = manager.get(reverse(url_name)).content.decode()

        tbody = html[html.index("<tbody") :]
        for button in re.findall(
            r"<(?:a|button)\b[^>]*class=\"btn[^\"]*\"[^>]*>\s*<i [^>]*></i>\s*</(?:a|button)>", tbody
        ):
            assert "aria-label=" in button, button

    @pytest.mark.parametrize(
        "url_name", ["lfs_manage_orders", "lfs_manage_carts", "lfs_manage_products_list", "lfs_manage_reviews"]
    )
    def test_rows_offer_no_delete_which_is_on_the_entrys_page(self, manager, url_name):
        self.make_all()

        html = manager.get(reverse(url_name)).content.decode()

        tbody = html[html.index("<tbody") :]
        assert "bi-trash" not in tbody

    @pytest.mark.parametrize("tab", ["waiting", "sent"])
    def test_a_rating_mail_row_opens_its_order(self, manager, tab):
        address = Address.objects.create()
        order = Order.objects.create(invoice_address=address, shipping_address=address, customer_lastname="Anna")
        if tab == "sent":
            OrderRatingMail.objects.create(order=order)
        else:
            from lfs.order.settings import CLOSED

            Order.objects.update(state=CLOSED, state_modified=timezone.now() - datetime.timedelta(days=21))

        html = manager.get(reverse("lfs_manage_rating_mails"), {"tab": tab}).content.decode()

        order_url = reverse("lfs_manage_order", args=[order.pk])
        row = re.search(r"<tr\b[^>]*>(?:(?!</tr>).)*Anna.*?</tr>", html, re.S).group(0)
        assert re.match(rf"<tr\b[^>]*onclick=\"window.location.href='{order_url}'\"", row)


def test_the_orders_on_a_customers_page_have_a_labelled_view_button(manager, order, customer):
    html = manager.get(reverse("lfs_manage_customer", args=[customer.pk])).content.decode()

    order_url = reverse("lfs_manage_order", args=[order.pk])
    buttons = re.findall(rf'<a href="{order_url}"[^>]*class="btn[^"]*"[^>]*>', html)
    assert buttons
    assert all("aria-label=" in button for button in buttons)
