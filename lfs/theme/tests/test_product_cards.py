"""Product cards in lists: two cards per row from the sm breakpoint, each with its image above its text."""

import re
from html.parser import HTMLParser

import pytest
from django.core.management import call_command
from django.urls import reverse
from lfs.catalog.models import Category, Product
from lfs.marketing.models import Topseller

VOID = {
    "area",
    "base",
    "br",
    "col",
    "embed",
    "hr",
    "img",
    "input",
    "link",
    "meta",
    "source",
    "track",
    "wbr",
}


class Cards(HTMLParser):
    """Collects the grid classes of every product card's column and of the image and text parts inside it."""

    def __init__(self) -> None:
        super().__init__()
        self.stack: list[list[str]] = []
        self.columns: list[set[str]] = []
        self.parts: list[set[str]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        classes = (dict(attrs).get("class") or "").split()
        grid = {c for c in classes if re.fullmatch(r"col(-\w+)*", c)}
        if "product" in classes and self.stack:
            self.columns.append(
                {c for c in self.stack[-1] if re.fullmatch(r"col(-\w+)*", c)}
            )
        if "product-image" in classes or "product-info" in classes:
            self.parts.append(grid)
        if tag not in VOID:
            self.stack.append(classes)

    def handle_endtag(self, tag: str) -> None:
        if tag not in VOID and self.stack:
            self.stack.pop()


@pytest.fixture
def shop(db):
    """A shop with a category, a subcategory, and a product that is also a topseller."""
    call_command("loaddata", "lfs_shop.xml", verbosity=0)
    fences = Category.objects.create(
        name="Fences", slug="fences", template=1
    )  # with subcategories
    Category.objects.create(name="Wooden fences", slug="wooden-fences", parent=fences)
    product = Product.objects.create(
        name="Fence board", slug="fence-board", active=True, price=10
    )
    Category.objects.create(name="Boards", slug="boards").products.add(product)
    Topseller.objects.create(product=product, position=1)


@pytest.mark.parametrize(
    "url",
    [
        reverse("lfs_shop_view"),
        reverse("lfs_category", kwargs={"slug": "boards"}),
        reverse("lfs_category", kwargs={"slug": "fences"}),
        reverse("lfs_search") + "?q=fence",
    ],
    ids=["topseller", "products of a category", "subcategories", "search results"],
)
def test_cards_stand_two_in_a_row_with_the_image_above_the_text(client, shop, url):
    """Image and text side by side in a card of half the width left too little room for title, text and price."""
    cards = Cards()
    cards.feed(client.get(url).content.decode())

    assert cards.columns
    assert all("col-sm-6" in column for column in cards.columns)
    assert cards.parts and all(part == {"col-12"} for part in cards.parts)
