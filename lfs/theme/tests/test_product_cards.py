"""Product cards in lists: two cards per row from the sm breakpoint, each with its image above its text."""

import re
from html.parser import HTMLParser

import pytest
from django.core.management import call_command
from django.urls import reverse
from lfs.catalog.models import Category, Image, Product

from lfs_theme.tests.test_product_images import png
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


def card_images(html: str) -> list[str]:
    """Return the img tag of every product card, in page order."""
    return re.findall(r'class="product-image[^"]*">\s*(?:<a [^>]*>\s*)?(<img\b[^>]*>)', html)


def with_image(product: Product) -> Product:
    """Give the product an image so its card shows a thumbnail."""
    Image(content=product, title=product.name, position=1).image.save(f"{product.slug}.png", png(200, 150))
    return product


@pytest.mark.parametrize(
    "url",
    [reverse("lfs_category", kwargs={"slug": "boards"}), reverse("lfs_search") + "?q=fence"],
    ids=["category", "search results"],
)
def test_product_name_in_a_card_is_an_h3(client, shop, url):
    """The page name is the h1 and the static block's headings are h2; product names rank below them."""
    html = client.get(url).content.decode()

    assert re.search(r'<h3 class="product-title">\s*<a [^>]*>\s*Fence board\s*</a>\s*</h3>', html)
    assert '<h2 class="product-title">' not in html


def test_category_loads_images_below_the_first_row_lazily(client, shop, settings, tmp_path):
    """The first row is in view and may hold the largest image; loading it lazily would delay it."""
    settings.MEDIA_ROOT = tmp_path
    Category.objects.filter(slug="boards").update(active_formats=True, product_cols=2, product_rows=2)
    boards = Category.objects.get(slug="boards")
    with_image(Product.objects.get(slug="fence-board"))
    for number in (2, 3):
        boards.products.add(
            with_image(Product.objects.create(name=f"Board {number}", slug=f"board-{number}", active=True, price=5))
        )

    images = card_images(client.get(reverse("lfs_category", kwargs={"slug": "boards"})).content.decode())

    assert ['loading="lazy"' in img for img in images] == [False, False, True]


def test_topseller_images_on_the_start_page_load_lazily(client, shop, settings, tmp_path):
    """They sit below the carousel, which is the start page's largest image."""
    settings.MEDIA_ROOT = tmp_path
    with_image(Product.objects.get(slug="fence-board"))

    [img] = card_images(client.get(reverse("lfs_shop_view")).content.decode())

    assert 'loading="lazy"' in img
