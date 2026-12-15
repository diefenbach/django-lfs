"""Every management page has the same head: a browser title "Object – Area – LFS" ("Area – LFS" on lists and
single pages), one heading that is the breadcrumb from the menu item to the object, and the header actions in one
place, in the order add, delete, view in shop, which fold into one menu on a narrow window.
"""

import re
from collections.abc import Callable
from html.parser import HTMLParser

import pytest
from django.contrib.auth.models import User
from django.contrib.contenttypes.models import ContentType
from django.test import Client
from django.urls import reverse
from reviews.models import Review

from lfs.cart.models import Cart
from lfs.catalog.models import Category, DeliveryTime, Product, Property, PropertyGroup, StaticBlock
from lfs.core.models import Action, ActionGroup
from lfs.customer.models import Customer
from lfs.customer_tax.models import CustomerTax
from lfs.discounts.models import Discount
from lfs.manufacturer.models import Manufacturer
from lfs.page.models import Page
from lfs.payment.models import PaymentMethod
from lfs.shipping.models import ShippingMethod
from lfs.tax.models import Tax
from lfs.voucher.models import VoucherGroup

pytestmark = pytest.mark.django_db

# Elements without an end tag, which must not count as an open level.
VOID_TAGS = ("area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr")


def text(fragment: str) -> str:
    """Return the text of an HTML fragment, tags removed and whitespace collapsed."""
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", fragment)).strip()


def menu_items(html: str) -> dict[str, str]:
    """Return the labels of the management's menu items by their link."""
    return {href: text(label) for href, label in re.findall(r'class="dropdown-item" href="([^"]+)">(.*?)</a>', html)}


def page_title(html: str) -> str:
    return text(re.search(r"<title>(.*?)</title>", html, re.S).group(1))


class _Header(HTMLParser):
    """Collects the headings of level one with their breadcrumb items, and the header actions (``#site-actions``):
    their icons in order, the toggles of the menu they fold into and the menus that hold them."""

    def __init__(self) -> None:
        super().__init__()
        self.h1s: list[str] = []
        self.crumbs: list[list[str]] = []
        self.action_icons: list[str] = []
        self.toggles = 0
        self.menus = 0
        self._in_h1 = False
        self._crumb_depth = 0
        self._actions_depth = 0
        self._depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = dict(attrs)
        classes = (attributes.get("class") or "").split()
        if tag not in VOID_TAGS:
            self._depth += 1
        if tag == "h1":
            self._in_h1 = True
            self.h1s.append("")
            self.crumbs.append([])
        elif self._in_h1 and "breadcrumb-item" in classes:
            self.crumbs[-1].append("")
            self._crumb_depth = self._depth
        if attributes.get("id") == "site-actions":
            self._actions_depth = self._depth
        elif self._actions_depth:
            if attributes.get("data-bs-toggle") == "dropdown":
                self.toggles += 1
            if "dropdown-menu" in classes:
                self.menus += 1
            if tag == "i":
                self.action_icons += [c for c in classes if c.startswith("bi-")]

    def handle_endtag(self, tag: str) -> None:
        if tag == "h1":
            self._in_h1 = False
        if self._depth == self._crumb_depth:
            self._crumb_depth = 0
        if self._depth == self._actions_depth:
            self._actions_depth = 0
        self._depth -= 1

    def handle_data(self, data: str) -> None:
        if self._in_h1:
            self.h1s[-1] += data
            if self._crumb_depth:
                self.crumbs[-1][-1] += data


def header(html: str) -> _Header:
    parser = _Header()
    parser.feed(html)
    parser.h1s = [" ".join(h.split()) for h in parser.h1s]
    parser.crumbs = [[" ".join(c.split()) for c in crumbs] for crumbs in parser.crumbs]
    return parser


def _page() -> tuple[str, str]:
    Page.objects.create(title="Root", slug="root")
    page = Page.objects.create(title="Imprint", slug="imprint")
    return reverse("lfs_manage_page", args=[page.id]), "Imprint"


def _action() -> tuple[str, str]:
    group = ActionGroup.objects.create(name="Header")
    action = Action.objects.create(title="Sale", link="/sale", group=group)
    return reverse("lfs_manage_action", args=[action.id]), "Sale"


def _review() -> tuple[str, str]:
    product = Product.objects.create(name="Apron", slug="apron")
    review = Review.objects.create(
        content_type=ContentType.objects.get_for_model(Product),
        content_id=product.id,
        user_name="Anna",
        score=5,
        comment="Nice",
    )
    return reverse("lfs_manage_review", args=[review.id]), str(review.id)


def _cart() -> tuple[str, str]:
    cart = Cart.objects.create(session="abc")
    return reverse("lfs_manage_cart", args=[cart.id]), str(cart.id)


def _customer() -> tuple[str, str]:
    customer = Customer.objects.create(session="abc")
    return reverse("lfs_manage_customer", args=[customer.id]), str(customer.id)


def _object(url_name: str, obj, title: str) -> tuple[str, str]:
    return reverse(url_name, args=[obj.id]), title


def _single(url_name: str) -> Callable[[], tuple[str, None]]:
    return lambda: (reverse(url_name), None)


# A representative page of each area: (the page's URL and the name of its object, or None on a list or a page of its
# own), and the menu item that leads to the area.
PAGES: dict[str, tuple[Callable[[], tuple[str, str | None]], str]] = {
    "category": (
        lambda: _object("lfs_manage_category", Category.objects.create(name="Roses", slug="r"), "Roses"),
        "lfs_manage_categories",
    ),
    "product": (
        lambda: _object("lfs_manage_product_data", Product.objects.create(name="Rake", slug="r"), "Rake"),
        "lfs_manage_products",
    ),
    "product overview": (_single("lfs_manage_products_list"), "lfs_manage_products_list"),
    "manufacturer": (
        lambda: _object("lfs_manage_manufacturer", Manufacturer.objects.create(name="Acme", slug="acme"), "Acme"),
        "lfs_manage_manufacturers",
    ),
    "images": (_single("lfs_manage_images_list"), "lfs_manage_images_list"),
    "property": (
        lambda: _object("lfs_manage_property", Property.objects.create(name="Colour"), "Colour"),
        "lfs_manage_properties",
    ),
    "property group": (
        lambda: _object("lfs_manage_property_group", PropertyGroup.objects.create(name="Garden"), "Garden"),
        "lfs_manage_property_groups",
    ),
    "orders": (_single("lfs_manage_orders"), "lfs_manage_orders"),
    "customer": (_customer, "lfs_manage_customers"),
    "cart": (_cart, "lfs_manage_carts"),
    "review": (_review, "lfs_manage_reviews"),
    "rating mails": (_single("lfs_manage_rating_mails"), "lfs_manage_rating_mails"),
    "discount": (
        lambda: _object("lfs_manage_discount", Discount.objects.create(name="Sale", value=10), "Sale"),
        "lfs_manage_discounts",
    ),
    "voucher group": (
        lambda: _object(
            "lfs_manage_voucher_group",
            VoucherGroup.objects.create(name="Spring", creator=User.objects.first()),
            "Spring",
        ),
        "lfs_manage_voucher_groups",
    ),
    "featured": (_single("lfs_manage_featured"), "lfs_manage_featured"),
    "topseller": (_single("lfs_manage_topseller"), "lfs_manage_topseller"),
    "back in stock": (_single("lfs_manage_back_in_stock"), "lfs_manage_back_in_stock"),
    "page": (_page, "lfs_manage_pages"),
    "static block": (
        lambda: _object("lfs_manage_static_block", StaticBlock.objects.create(name="Info"), "Info"),
        "lfs_manage_static_blocks",
    ),
    "action": (_action, "lfs_manage_actions"),
    "delivery time": (
        lambda: (reverse("lfs_manage_delivery_time", args=[DeliveryTime.objects.create(min=1, max=2).id]), None),
        "lfs_manage_delivery_times",
    ),
    "shipping method": (
        lambda: _object("lfs_manage_shipping_method", ShippingMethod.objects.create(name="DHL"), "DHL"),
        "lfs_manage_shipping",
    ),
    "payment method": (
        lambda: _object("lfs_manage_payment_method", PaymentMethod.objects.create(name="Bill"), "Bill"),
        "lfs_manage_payment_methods",
    ),
    "product tax": (
        lambda: (reverse("lfs_manage_tax", args=[Tax.objects.create(rate=19).id]), None),
        "lfs_manage_taxes",
    ),
    "customer tax": (
        lambda: (reverse("lfs_manage_customer_tax", args=[CustomerTax.objects.create(rate=19).id]), None),
        "lfs_manage_customer_taxes",
    ),
    "shop settings": (_single("lfs_manage_shop_data"), "lfs_manage_shop_data"),
    "tools": (_single("lfs_manage_tools"), "lfs_manage_tools"),
    "environment": (_single("lfs_manage_environment"), "lfs_manage_environment"),
}


@pytest.fixture
def german(settings) -> None:
    settings.LANGUAGE_CODE = "de"


def _open(manager: Client, name: str) -> tuple[str, str | None, str]:
    """Open the representative page of an area; return its HTML, the name of its object and its menu item's label."""
    make, menu_url_name = PAGES[name]
    url, obj = make()
    html = manager.get(url, follow=True).content.decode()
    return html, obj, menu_items(html)[reverse(menu_url_name)]


@pytest.mark.parametrize("name", PAGES)
def test_the_browser_title_names_the_object_the_area_and_lfs(manager: Client, german, name: str):
    """The title was empty on almost every page, so the browser's tabs and history could not be told apart."""
    html, obj, area = _open(manager, name)

    heading = header(html).crumbs[0]
    expected = [heading[-1], area, "LFS"] if len(heading) > 1 else [area, "LFS"]
    assert page_title(html) == " – ".join(expected)
    if obj is not None:
        assert page_title(html).startswith(f"{obj} – ")


@pytest.mark.parametrize("name", PAGES)
def test_the_page_has_one_heading_that_is_the_breadcrumb_from_the_menu_item(manager: Client, german, name: str):
    """Lists had no heading at all, object pages only a breadcrumb, the dashboard and the environment a heading of
    their own; a screen reader found no page heading on most pages."""
    html, obj, area = _open(manager, name)

    found = header(html)
    assert len(found.h1s) == 1, found.h1s
    crumbs = found.crumbs[0]
    assert crumbs[0] == area
    if obj is not None:
        assert crumbs[-1] == obj


# Pages whose header offers adding, deleting and viewing in the shop.
FULL_HEADERS = ["category", "product", "manufacturer", "page"]


@pytest.mark.parametrize("name", FULL_HEADERS)
def test_header_actions_are_in_the_order_add_delete_view_in_shop(manager: Client, name: str):
    """Categories hid adding and deleting in an "Actions" menu behind "View in shop", the other pages showed them
    first; the same action stood in a different place on each page."""
    html, _, _ = _open(manager, name)

    icons = [i for i in header(html).action_icons if i in ("bi-plus-circle", "bi-trash", "bi-box-arrow-up-right")]
    first = [icons.index(i) for i in ("bi-plus-circle", "bi-trash", "bi-box-arrow-up-right")]
    assert first == sorted(first), icons


# Pages without header actions: lists and pages of their own, and customers, which the management does not add or
# delete.
WITHOUT_ACTIONS = (
    "product overview",
    "images",
    "orders",
    "customer",
    "rating mails",
    "featured",
    "topseller",
    "back in stock",
    "shop settings",
)


@pytest.mark.parametrize("name", [name for name in PAGES if name not in WITHOUT_ACTIONS])
def test_header_actions_fold_into_one_menu(manager: Client, name: str):
    """On a phone the products' three header buttons took three lines and the categories used a menu of their own:
    every header now holds its actions in one menu, opened by one toggle where the window is narrow."""
    html, _, _ = _open(manager, name)

    found = header(html)
    assert found.action_icons, f"the {name} header shows no action; the test would pass without checking anything"
    assert (found.toggles, found.menus) == (1, 1)
