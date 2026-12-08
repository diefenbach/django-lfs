"""The lists of the management load their rows page by page while they are scrolled (lfs.manage.load_on_scroll),
tested through real requests as a shop manager for every such list: the page shows the first rows and a loader for
the next page, the loader's request returns only the rows of its page and the loader for the page after it, the last
page has no loader, the filters stay, and a request costs as many queries for page 5 as for page 1. The sidebars of
the detail pages start at the page that holds the open item."""

import re
from collections.abc import Callable
from dataclasses import dataclass

import pytest
from django.contrib.auth.models import User
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from reviews.models import Review

from lfs.addresses.models import Address
from lfs.cart.models import Cart
from lfs.catalog.models import Image, Product, Property, PropertyGroup
from lfs.customer.models import Customer
from lfs.order.models import Order

pytestmark = pytest.mark.django_db

HTMX = {"HTTP_HX_REQUEST": "true"}


def reviews(n: int) -> list[Review]:
    lamp = Product.objects.create(name="Lamp", slug="lamp")
    return [Review.objects.create(content=lamp, user_name=f"Reviewer {i}", score=4, comment="Nice") for i in range(n)]


def orders(n: int) -> list[Order]:
    address = Address.objects.create()
    return [
        Order.objects.create(invoice_address=address, shipping_address=address, customer_firstname=f"Customer {i}")
        for i in range(n)
    ]


def customers(n: int) -> list[Customer]:
    return [Customer.objects.create(user=User.objects.create_user(f"customer{i}")) for i in range(n)]


def carts(n: int) -> list[Cart]:
    return [Cart.objects.create(session=f"session-{i}") for i in range(n)]


def products(n: int) -> list[Product]:
    return [Product.objects.create(name=f"Product {i:03}", slug=f"product-{i}") for i in range(n)]


def images(n: int) -> list[Image]:
    return [Image.objects.create(title=f"Image {i}", image=f"image-{i}.jpg") for i in range(n)]


@dataclass
class List:
    """A list that loads on scroll: ``create`` makes n items for it and returns the list's URL."""

    name: str
    per_page: int
    create: Callable[[int], str]


def detail(url_name: str, kwarg: str, make: Callable[[int], list], first: int) -> Callable[[int], str]:
    """For a detail page's sidebar: make n items and return the page of the one the sidebar lists first, the item
    made at the index ``first``."""

    def create(n: int) -> str:
        items = make(n)
        return reverse(url_name, kwargs={kwarg: items[first].id})

    return create


def listed(url_name: str, make: Callable[[int], list]) -> Callable[[int], str]:
    def create(n: int) -> str:
        make(n)
        return reverse(url_name)

    return create


def property_group_products(n: int) -> str:
    products(n)
    group = PropertyGroup.objects.create(name="Lamps")
    return reverse("lfs_manage_property_group_products", kwargs={"id": group.id})


def property_group_properties(n: int) -> str:
    for i in range(n):
        Property.objects.create(name=f"Property {i:03}")
    group = PropertyGroup.objects.create(name="Lamps")
    return reverse("lfs_manage_property_group_properties", kwargs={"id": group.id})


def property_products(n: int) -> str:
    colour = Property.objects.create(name="Colour")
    group = PropertyGroup.objects.create(name="Shirts")
    group.properties.add(colour)
    group.products.add(*products(n))
    return reverse("lfs_manage_property_products", kwargs={"id": colour.id})


LISTS = [
    List("reviews", 30, listed("lfs_manage_reviews", reviews)),
    List("orders", 50, listed("lfs_manage_orders", orders)),
    List("customers", 30, listed("lfs_manage_customers", customers)),
    List("carts", 50, listed("lfs_manage_carts", carts)),
    List("products", 22, listed("lfs_manage_products_list", products)),
    List("images", 50, listed("lfs_manage_images_list", images)),
    List("image browser", 20, listed("tinymce_image_browser", images)),
    List("property group products", 25, property_group_products),
    List("property group properties", 25, property_group_properties),
    List("property products", 25, property_products),
    List("review sidebar", 10, detail("lfs_manage_review", "id", reviews, 0)),
    List("order sidebar", 8, detail("lfs_manage_order", "order_id", orders, -1)),
    List("customer sidebar", 10, detail("lfs_manage_customer", "customer_id", customers, -1)),
    List("cart sidebar", 10, detail("lfs_manage_cart", "id", carts, -1)),
]


def loader(html: str, direction: str = "next") -> str | None:
    """Return the URL the loader of the given direction requests, None if there is none."""
    match = re.search(rf'data-load-more="{direction}" href="([^"]*)"', html)
    return match.group(1).replace("&amp;", "&") if match else None


def count(html: str) -> str | None:
    """Return the number of entries the list shows in its header, None if it shows none."""
    match = re.search(r"data-list-count><span[^>]*>[^<]*</span>(\d+)<", html)
    return match.group(1) if match else None


def page_of(url: str) -> str | None:
    match = re.search(r"[?&]page=(\d+)", url)
    return match.group(1) if match else None


@pytest.mark.parametrize("lst", LISTS, ids=lambda lst: lst.name)
class TestEveryList:
    def test_the_page_shows_a_loader_for_the_second_page_instead_of_page_numbers(self, manager, lst):
        url = lst.create(lst.per_page + 1)

        html = manager.get(url, **(HTMX if lst.name == "image browser" else {})).content.decode()

        assert page_of(loader(html)) == "2"
        assert count(html) == (None if lst.name == "image browser" else str(lst.per_page + 1))
        assert loader(html).startswith(url.split("?")[0] + "?")
        assert 'class="pagination' not in html

    def test_the_loader_gets_only_the_rows_of_its_page_and_the_loader_of_the_next(self, manager, lst):
        url = lst.create(2 * lst.per_page + 1)

        second = manager.get(url, {"page": 2}, **HTMX)
        third = manager.get(url, {"page": 3}, **HTMX)

        html = second.content.decode()
        assert "<html" not in html and "<thead" not in html and "<form" not in html
        assert page_of(loader(html)) == "3"
        assert loader(third.content.decode()) is None  # the last page loads nothing more

    def test_a_page_beyond_the_last_is_not_found(self, manager, lst):
        url = lst.create(1)

        assert manager.get(url, {"page": 2}, **HTMX).status_code == 404

    def test_page_5_costs_as_many_queries_as_page_1(self, manager, lst):
        url = lst.create(5 * lst.per_page)

        counts = []
        for page in (1, 5):
            manager.get(url, {"page": page}, **HTMX)  # fills the caches (the shop, the user, carts' items)
            with CaptureQueriesContext(connection) as queries:
                assert manager.get(url, {"page": page}, **HTMX).status_code == 200
            counts.append(len(queries))

        assert counts[0] == counts[1]


class TestFilters:
    def test_the_next_reviews_follow_the_filter(self, manager):
        lamp = Product.objects.create(name="Lamp", slug="lamp")
        for i in range(70):
            Review.objects.create(content=lamp, user_name="Anna" if i % 2 else "Bob", score=4)
        manager.post(reverse("lfs_apply_review_filters_list"), {"name": "anna"})

        html = manager.get(reverse("lfs_manage_reviews")).content.decode()
        rows = manager.get(loader(html), **HTMX)

        assert [r["review"].user_name for r in rows.context["reviews_with_data"]] == ["Anna"] * 5

    def test_the_next_orders_follow_the_filter(self, manager):
        address = Address.objects.create()
        for i in range(120):
            Order.objects.create(
                invoice_address=address, shipping_address=address, customer_firstname="Jane" if i % 2 else "Bob"
            )
        manager.post(reverse("lfs_manage_set_order_filter"), {"name": "jane"})

        html = manager.get(reverse("lfs_manage_orders")).content.decode()
        rows = manager.get(loader(html), **HTMX)

        assert {o.customer_firstname for o in rows.context["page"]} == {"Jane"}
        assert len(rows.context["page"]) == 10

    def test_the_image_search_is_kept_by_the_loader(self, manager):
        for i in range(55):
            Image.objects.create(title=f"Beach {i}")
        for i in range(55):
            Image.objects.create(title=f"Tree {i}")

        html = manager.get(reverse("lfs_manage_images_list"), {"q": "bea"}).content.decode()
        rows = manager.get(loader(html), **HTMX)

        assert sorted(image.title for image in rows.context["images"]) == [f"Beach {i}" for i in range(5)]

    def test_the_property_group_products_keep_the_filter_of_the_session(self, manager):
        group = PropertyGroup.objects.create(name="Lamps")
        for i in range(30):
            Product.objects.create(name=f"Lamp {i:02}", slug=f"lamp-{i}")
            Product.objects.create(name=f"Chair {i:02}", slug=f"chair-{i}")

        html = manager.get(
            reverse("lfs_manage_property_group_products", kwargs={"id": group.id}), {"filter": "lamp"}
        ).content.decode()
        rows = manager.get(loader(html), **HTMX)

        assert [p.name for p in rows.context["page"]] == ["Lamp 25", "Lamp 26", "Lamp 27", "Lamp 28", "Lamp 29"]


def marked(html: str) -> list[str]:
    """Return the ids of the items the sidebar marks as the open one."""
    return re.findall(r'<a [^>]*data-id="(\d+)"[^>]*aria-current="page"', html)


class TestSidebar:
    def test_starts_at_the_page_of_the_open_order_and_marks_it(self, manager):
        oldest, *_ = items = orders(20)  # the newest first, 8 a page: the oldest is on page 3

        html = manager.get(reverse("lfs_manage_order", kwargs={"order_id": oldest.id})).content.decode()

        assert marked(html) == [str(oldest.id)]
        assert re.findall(r'<a [^>]*data-id="(\d+)"', html) == [str(o.id) for o in reversed(items[:4])]
        assert loader(html, "previous").endswith("?page=2&direction=previous")
        assert loader(html) is None

    def test_loads_the_orders_before_the_page_of_the_open_order(self, manager):
        oldest, *_ = items = orders(20)
        url = reverse("lfs_manage_order", kwargs={"order_id": oldest.id})

        html = manager.get(url, {"page": 2, "direction": "previous"}, **HTMX).content.decode()

        assert re.findall(r'<a [^>]*data-id="(\d+)"', html) == [str(o.id) for o in reversed(items[4:12])]
        assert loader(html, "previous").endswith("?page=1&direction=previous")
        assert loader(html) is None  # the page after them is shown already

    def test_starts_at_the_first_page_when_the_filter_hides_the_open_order(self, manager):
        oldest, *_ = orders(20)
        Order.objects.filter(pk=oldest.pk).update(customer_firstname="Hidden")
        manager.post(reverse("lfs_manage_set_order_filter"), {"name": "customer"})

        html = manager.get(reverse("lfs_manage_order", kwargs={"order_id": oldest.id})).content.decode()

        assert marked(html) == []
        assert loader(html, "previous") is None
        assert page_of(loader(html)) == "2"

    @pytest.mark.parametrize(
        "url_name, kwarg, make",
        [
            ("lfs_manage_review", "id", reviews),
            ("lfs_manage_customer", "customer_id", customers),
            ("lfs_manage_cart", "id", carts),
        ],
    )
    def test_every_sidebar_shows_and_marks_the_open_item_far_down(self, manager, url_name, kwarg, make):
        items = make(35)
        html = manager.get(reverse(url_name, kwargs={kwarg: items[0].id})).content.decode()
        far = [i for i in items if str(i.id) not in re.findall(r'data-id="(\d+)"', html)][0]

        html = manager.get(reverse(url_name, kwargs={kwarg: far.id})).content.decode()

        assert marked(html) == [str(far.id)]
        assert loader(html, "previous") is not None
