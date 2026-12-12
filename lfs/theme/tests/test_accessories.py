"""Accessories tab of the product page: one row per accessory with image, full name and price; checked ones go into
the cart with the product."""

import io
from html.parser import HTMLParser

import pytest
from django.core.files.base import ContentFile
from django.core.management import call_command
from django.urls import reverse
from PIL import Image as PILImage

from lfs.cart.utils import get_cart
from lfs.catalog.models import Image, Product, ProductAccessories
from lfs.catalog.settings import PRODUCT_WITH_VARIANTS, VARIANT

LONG_NAME = "Stainless steel screw with a countersunk head 5 x 60"


class AccessoryRows(HTMLParser):
    """Collects per accessory row its text, its inputs and its images."""

    def __init__(self) -> None:
        super().__init__()
        self.depth = 0
        self.rows: list[dict] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = dict(attrs)
        if not self.depth:
            if "accessory-row" in (attributes.get("class") or "").split():
                self.depth = 1
                self.rows.append({"text": "", "inputs": {}, "images": []})
            return
        if tag == "input":
            self.rows[-1]["inputs"][attributes["name"]] = attributes.get("value", "on")
        elif tag == "img":
            self.rows[-1]["images"].append(attributes["src"])
        else:
            self.depth += 1

    def handle_endtag(self, tag: str) -> None:
        if self.depth:
            self.depth -= 1

    def handle_data(self, data: str) -> None:
        if self.depth:
            self.rows[-1]["text"] += " " + data


@pytest.fixture
def decking(db, settings, tmp_path):
    """A decking board with two accessories: a screw with an image (one packet) and a clip (four at a time)."""
    settings.MEDIA_ROOT = tmp_path
    call_command("loaddata", "lfs_shop.xml", verbosity=0)
    decking = Product.objects.create(name="Decking", slug="decking", active=True, price=10)
    screw = Product.objects.create(name=LONG_NAME, slug="screw", active=True, price=45.57)
    clip = Product.objects.create(name="Clip", slug="clip", active=True, price=4)
    buffer = io.BytesIO()
    PILImage.new("RGB", (100, 100)).save(buffer, "PNG")
    Image(content=screw, title="Screw", position=0).image.save("screw.png", ContentFile(buffer.getvalue()))
    ProductAccessories.objects.create(product=decking, accessory=screw, quantity=1, position=1)
    ProductAccessories.objects.create(product=decking, accessory=clip, quantity=4, position=2)
    return decking


def rows(client) -> list[dict]:
    """Return the accessory rows of the decking's page, their text with whitespace collapsed."""
    parser = AccessoryRows()
    parser.feed(client.get(reverse("lfs_product", kwargs={"slug": "decking"})).content.decode())
    return [{**row, "text": " ".join(row["text"].split())} for row in parser.rows]


def test_each_accessory_shows_its_full_name_and_its_price(client, decking):
    """The name was cut after five words; Quantity and Total repeated the price, since the quantity is mostly 1."""
    screw, _clip = rows(client)

    assert screw["text"] == f"{LONG_NAME} 45.57 EUR"  # tests run in English


def test_an_accessory_added_more_than_once_shows_quantity_times_price(client, decking):
    _screw, clip = rows(client)

    assert clip["text"] == "Clip 4 × 4.00 EUR = 16.00 EUR"


def test_each_accessory_shows_its_image(client, decking):
    screw, clip = rows(client)

    assert len(screw["images"]) == 1 and screw["images"][0].endswith(".60x60.png")
    assert clip["images"] == []


def test_checked_accessories_go_into_the_cart_with_their_quantity(client, decking):
    """The checkbox and the quantity of each row are the fields add_to_cart reads."""
    screw, clip = rows(client)
    form = {"product_id": decking.id, "quantity": "1", "action": "add-to-cart", **screw["inputs"], **clip["inputs"]}

    response = client.post(reverse("lfs_add_to_cart"), form)

    amounts = {item.product.slug: item.amount for item in get_cart(response.wsgi_request).get_items()}
    assert amounts == {"decking": 1, "screw": 1, "clip": 4}


def test_only_deliverable_accessories_are_offered(client, decking):
    """A sold-out or undeliverable accessory got a checkbox, but add_to_cart silently skipped it."""
    sold_out = Product.objects.create(
        name="Sold out", slug="sold-out", active=True, price=1, manage_stock_amount=True, stock_amount=0
    )
    undeliverable = Product.objects.create(name="Undeliverable", slug="undeliverable", active=True, deliverable=False)
    for position, accessory in enumerate((sold_out, undeliverable), start=3):
        ProductAccessories.objects.create(product=decking, accessory=accessory, position=position)

    assert [row["text"].split()[0] for row in rows(client)] == [LONG_NAME.split()[0], "Clip"]


def test_an_accessory_with_variants_is_offered_only_if_its_default_variant_is_deliverable(client, decking):
    """It goes into the cart as its default variant, so that variant decides, as in add_accessory_to_cart."""
    for name, deliverable in (("Lamp", True), ("Stool", False)):
        parent = Product.objects.create(name=name, slug=name.lower(), active=True, sub_type=PRODUCT_WITH_VARIANTS)
        Product.objects.create(
            name=f"{name} red",
            slug=f"{name.lower()}-red",
            active=True,
            parent=parent,
            sub_type=VARIANT,
            deliverable=deliverable,
        )
        ProductAccessories.objects.create(product=decking, accessory=parent, position=3)

    assert [row["text"].split()[0] for row in rows(client)] == [LONG_NAME.split()[0], "Clip", "Lamp"]


def test_accessories_stand_in_the_buy_box_above_the_cart_button(client, decking):
    """In a tab below the product, the checkboxes were out of sight of the cart button they belong to."""
    html = client.get(reverse("lfs_product", kwargs={"slug": "decking"})).content.decode()

    assert 'id="accessories-tab"' not in html
    assert html.index('class="accessory-list"') < html.index('value="add-to-cart"')
    assert html.index('value="add-to-cart"') < html.index('id="product-tabs"')


def test_no_accessories_without_a_cart_button(client, decking):
    """Checked accessories go into the cart with the product; without its cart button they cannot be bought."""
    Product.objects.filter(slug="decking").update(deliverable=False)

    html = client.get(reverse("lfs_product", kwargs={"slug": "decking"})).content.decode()

    assert 'value="add-to-cart"' not in html
    assert "accessory-row" not in html
