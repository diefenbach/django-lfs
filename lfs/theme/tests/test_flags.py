"""The flags of product page and product cards: not deliverable, and sale with its discount.

A visitor sees them before the price; a wrong flag promises a discount that the cart does not give.
"""

import re

import pytest
from django.core.management import call_command
from django.urls import reverse
from django.utils import translation

from lfs.catalog.models import Category, Product
from lfs.catalog.settings import CHOICES_YES, PRODUCT_WITH_VARIANTS, VARIANT


@pytest.fixture
def fences(db):
    """A fence category with a plain fence at 100.00."""
    call_command("loaddata", "lfs_shop.xml", verbosity=0)
    category = Category.objects.create(name="Zäune", slug="zaeune")
    fence = Product.objects.create(name="Lattenzaun", slug="lattenzaun", active=True, price=100)
    category.products.add(fence)
    return fence


def get(client, url: str) -> str:
    """Render ``url`` in German, the shop's language."""
    with translation.override("de"):
        response = client.get(url)
    assert response.status_code == 200
    return response.content.decode()


def product_page(client, slug: str) -> str:
    return get(client, reverse("lfs_product", kwargs={"slug": slug}))


def status_row(html: str) -> str:
    """The row above the price with the delivery status on the left and the flags on the right."""
    return html[html.index('<div class="product-status">') : html.index('<div class="product-price')]


def flags(html: str) -> list[str]:
    """Text of each flag in ``html``, in order."""
    return [
        re.sub(r"<[^>]+>|\s+", " ", text).strip()
        for text in re.findall(r'<div class="(?:product|card)-flag [^"]*">(.*?)</div>', html, re.S)
    ]


def card(html: str, slug: str) -> str:
    """The card of the product ``slug`` in a product list, up to the next card."""
    start = html.rindex('<div class="product row', 0, html.index(f'href="/product/{slug}/"'))
    end = html.find('<div class="product row', start + 1)
    return html[start : end if end != -1 else len(html)]


def card_flags(html: str, slug: str) -> list[str]:
    """Texts of the flags above the image of the card of ``slug``."""
    text = card(html, slug)
    row = text[text.index('<div class="card-flag-row">') : text.index('<div class="product-image')]
    return [
        re.sub(r"<[^>]+>|\s+", " ", flag).strip()
        for flag in re.findall(r'<div class="card-flag [^"]*">(.*?)</div>', row, re.S)
    ]


def put_on_sale(product: Product, price: float) -> None:
    product.for_sale = True
    product.for_sale_price = price
    product.save()


def test_product_without_sale_shows_no_flag(client, fences):
    assert flags(status_row(product_page(client, "lattenzaun"))) == []


def test_sale_flag_names_the_discount_in_whole_percent(client, fences):
    put_on_sale(fences, 79)

    assert flags(status_row(product_page(client, "lattenzaun"))) == ["Sale −21 %"]


def test_sale_price_not_below_the_standard_price_shows_no_sale_flag(client, fences):
    """A sale price that saves nothing must not be advertised as a discount."""
    put_on_sale(fences, 100)

    assert flags(status_row(product_page(client, "lattenzaun"))) == []


def test_not_deliverable_product_says_so_in_place_of_the_delivery_time(client, fences):
    fences.deliverable = False
    fences.save()

    row = status_row(product_page(client, "lattenzaun"))

    assert '<div class="not-deliverable-badge">' in row
    assert "Zurzeit nicht lieferbar" in row
    assert "Lieferzeit" not in row


def test_card_shows_not_deliverable_and_sale(client, fences):
    fences.deliverable = False
    fences.save()
    put_on_sale(fences, 75)

    html = get(client, reverse("lfs_category", kwargs={"slug": "zaeune"}))

    assert card_flags(html, "lattenzaun") == ["Nicht lieferbar", "Sale −25 %"]


def test_card_of_a_plain_product_has_no_flag(client, fences):
    html = get(client, reverse("lfs_category", kwargs={"slug": "zaeune"}))

    assert card_flags(html, "lattenzaun") == []


def test_card_of_a_product_with_variants_shows_the_flags_of_its_default_variant(client, fences):
    """The card shows the default variant's price, so its sale flag must be the default variant's too."""
    gate = Product.objects.create(
        name="Gartentor", slug="gartentor", active=True, price=200, sub_type=PRODUCT_WITH_VARIANTS
    )
    variant = Product.objects.create(
        name="Gartentor 1 m",
        slug="gartentor-1m",
        active=True,
        price=200,
        active_price=True,
        sub_type=VARIANT,
        parent=gate,
        for_sale_price=150,
        active_for_sale=CHOICES_YES,
        active_for_sale_price=True,
        deliverable=False,
    )
    gate.default_variant = variant
    gate.save()
    Category.objects.get(slug="zaeune").products.add(gate)

    html = get(client, reverse("lfs_category", kwargs={"slug": "zaeune"}))

    # The card links to the default variant.
    assert card_flags(html, "gartentor-1m") == ["Nicht lieferbar", "Sale −25 %"]
