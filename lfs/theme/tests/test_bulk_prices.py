"""Bulk prices of the product page (optional lfs_bulk_prices add-on): one line with the lowest price that opens the
price steps below it, and prices that keep one asterisk when the add-on updates them for a new amount."""

import json
import re
from html.parser import HTMLParser

import pytest
from django.conf import settings
from django.core.management import call_command
from django.db import connection
from django.test import override_settings
from django.urls import reverse

from lfs.catalog.models import Product

pytestmark = pytest.mark.skipif(
    not __import__("importlib").util.find_spec("lfs_bulk_prices"), reason="needs the lfs_bulk_prices add-on"
)

CALCULATOR = "lfs_bulk_prices.calculator.BulkPricesCalculator"


class Texts(HTMLParser):
    """Collects text and attributes of the elements with a given class."""

    def __init__(self, css_class: str) -> None:
        super().__init__()
        self.css_class = css_class
        self.depth = 0
        self.found: list[dict] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = dict(attrs)
        if self.depth:
            self.depth += tag not in ("input", "img")
        elif self.css_class in (attributes.get("class") or "").split():
            self.depth = 1
            self.found.append({**attributes, "text": ""})

    def handle_endtag(self, tag: str) -> None:
        if self.depth:
            self.depth -= 1

    def handle_data(self, data: str) -> None:
        if self.depth:
            self.found[-1]["text"] += " " + data


def find(html: str, css_class: str) -> list[dict]:
    """Return the elements with the class ``css_class``, their text with whitespace collapsed."""
    parser = Texts(css_class)
    parser.feed(html)
    return [{**element, "text": " ".join(element["text"].split())} for element in parser.found]


@pytest.fixture
def decking(transactional_db):
    """A 3 m decking board at 10.00 per piece, 9.50 from 15 pieces and 9.00 from 30, with the add-on installed."""
    with override_settings(
        INSTALLED_APPS=[*settings.INSTALLED_APPS, "lfs_bulk_prices"],
        ROOT_URLCONF="lfs_theme.tests.urls_with_bulk_prices",
    ):
        from lfs_bulk_prices.models import BulkPrice

        with connection.schema_editor() as editor:
            editor.create_model(BulkPrice)
        call_command("loaddata", "lfs_shop.xml", verbosity=0)
        decking = Product.objects.create(
            name="Decking",
            slug="decking",
            active=True,
            price=10,
            price_calculator=CALCULATOR,
            active_base_price=1,
            base_price_unit="m",
            base_price_amount=3,
        )
        for amount, price in ((1, 10), (15, 9.5), (30, 9)):
            BulkPrice.objects.create(
                product=decking,
                amount=amount,
                price_absolute=price,
                price_percentual=price * 10,
            )
        yield decking
        with connection.schema_editor() as editor:
            editor.delete_model(BulkPrice)


def page(client) -> str:
    return client.get(reverse("lfs_product", kwargs={"slug": "decking"})).content.decode()


def test_one_line_shows_the_lowest_price_and_opens_the_steps(client, decking):
    """It was a dark box whose table lay over the variant fields; now the steps open below the line."""
    html = page(client)

    (toggle,) = find(html, "bulk-prices-toggle")
    assert toggle["text"] == "Bulk discounts: from 9.00 EUR*"  # tests run in English
    (steps,) = find(html, "collapse")
    assert toggle["data-bs-target"] == f"#{steps['id']}" and toggle["aria-expanded"] == "false"


def test_the_steps_show_amount_price_and_discount(client, decking):
    rows = re.findall(r"<tr>(.*?)</tr>", find_steps(page(client)), re.S)

    cells = [[" ".join(cell.split()) for cell in re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)] for row in rows]
    assert [row[:2] + row[3:] for row in cells if row] == [
        ["1", "10.00 EUR*", ""],
        ["15", "9.50 EUR*", "−5.00 %"],
        ["30", "9.00 EUR*", "−10.00 %"],
    ]


def find_steps(html: str) -> str:
    start = html.index('<table class="bulk-prices-steps"')
    return html[start : html.index("</table>", start)]


def test_prices_keep_one_asterisk_after_a_new_amount(client, decking):
    """The add-on sends prices with their asterisk; the page added one more after them ("9.50 EUR**")."""
    html = page(client)
    update_url = re.search(r'bulk_prices_update_url="([^"]*)"', html)[1]

    prices = json.loads(client.get(update_url, {"amount": 15}).content)

    # What frontend.js does: put the new price into the element it selects, inside its price line.
    for line, selected, key in (
        ("standard-price", "standard-price-value", "standard_price"),
        ("base-price", "money", "base_price"),
    ):
        (text,) = [element["text"] for element in find(html, line)]
        (old,) = [element["text"] for element in find(html, selected) if element["text"] in text]
        assert text.replace(old, prices[key]).count("*") == 1, text
