"""Product cards in lists: two cards per row from the sm breakpoint, each with its image above its text."""

import re
from html.parser import HTMLParser

import pytest
from django.urls import reverse
from lfs.catalog.models import Category, Image, Product
from lfs.core.models import Shop

from lfs.theme.tests.test_product_images import png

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
            self.columns.append({c for c in self.stack[-1] if re.fullmatch(r"col(-\w+)*", c)})
        if "product-image" in classes or "product-info" in classes:
            self.parts.append(grid)
        if tag not in VOID:
            self.stack.append(classes)

    def handle_endtag(self, tag: str) -> None:
        if tag not in VOID and self.stack:
            self.stack.pop()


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
def test_cards_stand_two_in_a_row_on_phones_with_the_image_above_the_text(client, shop, url):
    """Two cards in a row from the smallest width; image and text beside each other left too little room in a card."""
    cards = Cards()
    cards.feed(client.get(url).content.decode())

    assert cards.columns
    assert all("col-6" in column for column in cards.columns)
    assert cards.parts and all(part == {"col-12"} for part in cards.parts)


def card_images(html: str) -> list[str]:
    """Return the img tag of every product card, in page order."""
    return re.findall(r'class="[^"]*product-image[^"]*">\s*(?:<a [^>]*>\s*)?(<img\b[^>]*>)', html)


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


@pytest.mark.parametrize(
    "url",
    [
        reverse("lfs_category", kwargs={"slug": "boards"}),
        reverse("lfs_search") + "?q=fence",
        reverse("lfs_shop_view"),
    ],
    ids=["category", "search results", "start page"],
)
def test_card_images_are_the_300px_thumbnail_with_its_size(client, shop, settings, tmp_path, url):
    """A wide card showed the 200px thumbnail with empty space beside it; the 300px one fills it without blur.
    Width and height keep the space while the image loads, so the list does not jump."""
    settings.MEDIA_ROOT = tmp_path
    product = Product.objects.get(slug="fence-board")
    Image(content=product, title=product.name, position=1).image.save("board.png", png(800, 600))

    [img] = card_images(client.get(url).content.decode())

    assert re.search(r'src="[^"]*\.300x300\.png"', img)
    assert 'width="300"' in img and 'height="225"' in img


def test_subcategory_cards_show_the_300px_thumbnail(client, shop, settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    Category.objects.get(slug="wooden-fences").image.save("wooden.png", png(800, 600))

    html = client.get(reverse("lfs_category", kwargs={"slug": "fences"})).content.decode()

    assert re.search(r'<img[^>]*src="[^"]*wooden[^"]*\.300x300\.png"', html)


def with_portlets(*slot_names: str) -> None:
    """Put a text portlet into each of the given slots of the shop, so every page shows that side column."""
    from portlets.models import PortletAssignment, Slot

    from lfs.core.models import Shop
    from lfs.portlet.models import TextPortlet

    for name in slot_names:
        PortletAssignment.objects.create(
            slot=Slot.objects.get_or_create(name=name)[0],
            content=Shop.objects.get(),
            portlet=TextPortlet.objects.create(title="Service", text="Call us"),
        )


def card_columns(client, url: str) -> set[str]:
    """Return the grid classes of the product cards' columns on the page, each card's as one sorted string."""
    cards = Cards()
    cards.feed(client.get(url).content.decode())
    return {" ".join(sorted(column)) for column in cards.columns}


CATEGORY = reverse("lfs_category", kwargs={"slug": "boards"})


def test_grid_between_both_portlet_columns_has_at_most_two_cards_in_a_row(client, shop):
    """Between both side columns the products have only half of the page; three or four cards there were too narrow."""
    Category.objects.filter(slug="boards").update(active_formats=True, product_cols=4)
    with_portlets("Left", "Right")

    assert card_columns(client, CATEGORY) == {"col-6"}


def test_grid_beside_one_portlet_column_has_three_cards_in_a_row_from_xl(client, shop):
    with_portlets("Right")

    assert card_columns(client, CATEGORY) == {"col-6 col-xl-4"}


def test_search_results_fill_the_width_up_to_the_shops_product_cols(client, shop):
    """The search shows no portlet columns, so their flags must not narrow its grid; the shop's cols (3) limit it."""
    with_portlets("Left", "Right")

    assert card_columns(client, reverse("lfs_search") + "?q=fence") == {"col-6 col-lg-4"}


def test_grid_without_portlets_has_up_to_four_cards_in_a_row(client, shop):
    Category.objects.filter(slug="boards").update(active_formats=True, product_cols=4)

    assert card_columns(client, CATEGORY) == {"col-6 col-lg-4 col-xl-3"}


def test_product_cols_of_the_category_is_the_upper_limit_of_cards_in_a_row(client, shop):
    """The category's "Product cols" lowered nothing: a category set to two columns showed four on wide screens."""
    Category.objects.filter(slug="boards").update(active_formats=True, product_cols=2)

    assert card_columns(client, CATEGORY) == {"col-6"}


def test_the_shops_default_of_one_product_col_sets_no_limit(client, shop):
    """The management offers no field for the format any more, and a shop's product cols are 1 unless set long ago:
    one card a row would be the grid of nearly every shop."""
    Shop.objects.update(product_cols=1)

    assert card_columns(client, CATEGORY) == {"col-6 col-lg-4 col-xl-3"}
