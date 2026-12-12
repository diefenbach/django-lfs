"""Added-to-cart page: the Add button of an accessory puts it into the cart and refreshes the list of added items and
the cart badge of the header."""

from html.parser import HTMLParser

import pytest
from django.core.management import call_command
from django.test import Client
from django.urls import reverse

from lfs.cart.utils import get_cart
from lfs.catalog.models import Product, ProductAccessories
from lfs.catalog.settings import CONFIGURABLE_PRODUCT


class AccessoryForms(HTMLParser):
    """Collects the forms of the accessory rows (attributes and fields) and the ids of all elements."""

    def __init__(self) -> None:
        super().__init__()
        self.forms: list[dict] = []
        self.ids: set[str] = set()
        self.in_form = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = dict(attrs)
        if attributes.get("id"):
            self.ids.add(attributes["id"])
        if tag == "form" and "atc-add" in (attributes.get("class") or "").split():
            self.in_form = True
            self.forms.append({"attrs": attributes, "fields": {}})
        elif tag == "input" and self.in_form:
            self.forms[-1]["fields"][attributes["name"]] = attributes.get("value", "")

    def handle_endtag(self, tag: str) -> None:
        if tag == "form":
            self.in_form = False


class Badges(HTMLParser):
    """Collects the attributes and the text of the cart badges (class `cart-items-count`)."""

    def __init__(self) -> None:
        super().__init__()
        self.badges: list[dict] = []
        self.in_badge = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = dict(attrs)
        self.in_badge = "cart-items-count" in (attributes.get("class") or "").split()
        if self.in_badge:
            self.badges.append({"attrs": attributes, "text": ""})

    def handle_endtag(self, tag: str) -> None:
        self.in_badge = False

    def handle_data(self, data: str) -> None:
        if self.in_badge:
            self.badges[-1]["text"] += data.strip()


def badges(html: str) -> list[dict]:
    """The cart badges in ``html``."""
    parser = Badges()
    parser.feed(html)
    return parser.badges


@pytest.fixture
def decking(db):
    """A decking board whose accessory is a clip, four at a time."""
    call_command("loaddata", "lfs_shop.xml", verbosity=0)
    decking = Product.objects.create(name="Decking", slug="decking", active=True, price=10)
    clip = Product.objects.create(name="Clip", slug="clip", active=True, price=4)
    ProductAccessories.objects.create(product=decking, accessory=clip, quantity=4, position=1)
    return decking


def added_to_cart_page(decking: Product) -> tuple[Client, str]:
    """Put the decking into the cart; return the client (with CSRF checks) and the added-to-cart page."""
    client = Client(enforce_csrf_checks=True)
    client.get(reverse("lfs_product", kwargs={"slug": "decking"}))  # sets the CSRF cookie
    token = client.cookies["csrftoken"].value
    form = {"product_id": decking.id, "quantity": "1", "action": "add-to-cart", "csrfmiddlewaretoken": token}
    assert client.post(reverse("lfs_add_to_cart"), form).status_code == 302
    return client, client.get(reverse("lfs_added_to_cart")).content.decode()


def test_add_button_puts_the_accessory_into_the_cart_and_refreshes_the_added_items(decking):
    """The button was a plain link: it opened the bare list of added items as a page, and added one clip, not four."""
    client, page = added_to_cart_page(decking)
    parser = AccessoryForms()
    parser.feed(page)

    [form] = parser.forms
    clip = Product.objects.get(slug="clip")
    assert form["attrs"]["hx-post"] == reverse("lfs_add_accessory_to_cart", args=[clip.id])
    target = form["attrs"]["hx-target"]
    assert target.startswith("#") and target[1:] in parser.ids

    response = client.post(form["attrs"]["hx-post"], form["fields"])

    assert response.status_code == 200
    assert "Clip" in response.content.decode()
    amounts = {item.product.slug: item.amount for item in get_cart(response.wsgi_request).get_items()}
    assert amounts == {"decking": 1, "clip": 4}


def test_add_button_also_updates_the_cart_badge(decking):
    """The badge in the header kept the old count until the next page load."""
    client, page = added_to_cart_page(decking)
    parser = AccessoryForms()
    parser.feed(page)
    [form] = parser.forms
    [badge] = badges(page)  # one badge only: the list of added items inside the page brings none

    response = client.post(form["attrs"]["hx-post"], form["fields"], headers={"HX-Request": "true"})

    [new_badge] = badges(response.content.decode())
    assert badge["text"] == "1" and new_badge["text"] == "5"
    # htmx swaps an out-of-band element into the one with the same id.
    assert new_badge["attrs"]["hx-swap-oob"] == "true"
    assert new_badge["attrs"]["id"] == badge["attrs"]["id"]


def test_a_configurable_accessory_gets_a_link_to_configure_it_instead_of_the_add_button(decking):
    """It cannot be added without the customer's choices; its Add button ended in a 500."""
    shirt = Product.objects.create(name="Shirt", slug="shirt", active=True, price=5, sub_type=CONFIGURABLE_PRODUCT)
    ProductAccessories.objects.create(product=decking, accessory=shirt, quantity=1, position=2)

    _, page = added_to_cart_page(decking)
    parser = AccessoryForms()
    parser.feed(page)

    clip = Product.objects.get(slug="clip")
    assert [form["attrs"]["action"] for form in parser.forms] == [reverse("lfs_add_accessory_to_cart", args=[clip.id])]
    assert f'<a class="btn btn-sm btn-outline-primary" href="{shirt.get_absolute_url()}">' in page


def test_only_deliverable_accessories_are_offered(decking):
    """A sold-out accessory got an Add button that answered with a 404."""
    sold_out = Product.objects.create(
        name="Sold out", slug="sold-out", active=True, price=1, manage_stock_amount=True, stock_amount=0
    )
    ProductAccessories.objects.create(product=decking, accessory=sold_out, quantity=1, position=2)

    _, page = added_to_cart_page(decking)
    parser = AccessoryForms()
    parser.feed(page)

    clip = Product.objects.get(slug="clip")
    assert [form["attrs"]["action"] for form in parser.forms] == [reverse("lfs_add_accessory_to_cart", args=[clip.id])]
    assert "Sold out" not in page
