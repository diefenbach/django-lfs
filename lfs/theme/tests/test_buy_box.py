"""Product page buy box: the stars tell how many reviews they stand for and lead to them; price and unit read the
same way on every product, the amount large, the unit small below it."""

import re

import pytest
from django.contrib.contenttypes.models import ContentType
from django.core.management import call_command
from django.urls import reverse
from django.utils import translation

from lfs.catalog.models import Product
from reviews.models import Review


@pytest.fixture
def board(db):
    """A board sold per piece, with two active reviews and an inactive one."""
    call_command("loaddata", "lfs_shop.xml", verbosity=0)
    board = Product.objects.create(name="Board", slug="board", active=True, price=10, price_unit="Stück")
    content_type = ContentType.objects.get_for_model(Product)
    for score, active in ((5, True), (4, True), (1, False)):
        Review.objects.create(
            content_type=content_type, content_id=board.id, user_name="Kunde", score=score, active=active
        )
    return board


def page(client) -> str:
    with translation.override("de"):
        return client.get(reverse("lfs_product", kwargs={"slug": "board"})).content.decode()


def test_stars_show_the_number_of_reviews_and_link_to_them(client, board):
    """Five stars alone did not tell whether one customer or fifty had rated the product."""
    link = re.search(r'<a class="average-rating[^"]*" href="#reviews"[^>]*>(.*?)</a>', page(client), re.S)

    assert link and re.search(r'average-rating-amount">\(2\)<', link.group(1))


def test_unit_stands_small_below_the_price(client, board):
    """In one large line with the amount ("10,00 EUR* / Stück") the unit read like part of the price."""
    prices = page(client)
    prices = prices[prices.index('class="prices') :]
    price = re.search(r'<span class="standard-price-value">(.*?)</span>\s*(.*?)</div>', prices, re.S)

    assert price.group(1).strip() == "10,00 EUR*"
    assert re.fullmatch(r'<span class="price-unit">pro Stück</span>', price.group(2).strip())


def test_short_description_stands_beside_the_price(client, board):
    """The buy box showed the price beside an empty area; the short description holds the product's key facts."""
    Product.objects.filter(slug="board").update(short_description="<p>Larch, planed, 25 x 50 mm</p>")

    html = page(client)
    summary = html[html.index('class="buy-summary"') :]

    assert summary.index("Larch, planed, 25 x 50 mm") < summary.index('class="standard-price-value"')


def test_no_short_description_that_only_repeats_the_name(client, board):
    Product.objects.filter(slug="board").update(short_description="<p>Board</p>")

    assert "buy-short-description" not in page(client)


def test_phones_get_a_buy_bar_that_shows_only_through_the_script(client, board):
    """On phones price and cart button scroll out of view above the long description; the bar at the bottom keeps
    them at hand. It comes hidden: product.js fills in the price and shows it, and without the script its button
    would click nothing."""
    html = page(client)
    bar = re.search(r'<div class="buy-bar" id="buy-bar"( hidden)?>(.*?)</button>\s*</div>', html, re.S)

    assert bar and bar.group(1) == " hidden"
    assert re.search(r'class="btn btn-primary buy-bar-button">.*In den Warenkorb', bar.group(2), re.S)
    assert re.search(r'<button type="button" class="buy-bar-bulk"[^>]*hidden>', bar.group(2))
