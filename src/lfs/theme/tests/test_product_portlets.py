"""Product portlets (for sale, latest, featured, topseller, recent and related products): one row per product with a
thumbnail, the name and the price the product shows elsewhere, and the VAT note once below the rows."""

import re

import pytest
from django.core.cache import cache
from django.core.management import call_command
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from portlets.models import Portlet, PortletAssignment, Slot

from lfs.catalog.models import Category, Image, Product
from lfs.catalog.settings import CATEGORY_VARIANT_CHEAPEST_PRICES, PRODUCT_WITH_VARIANTS, VARIANT
from lfs.marketing.models import FeaturedProduct, Topseller
from lfs.portlet.models import (
    FeaturedPortlet,
    ForsalePortlet,
    LatestPortlet,
    RecentProductsPortlet,
    RelatedProductsPortlet,
    TopsellerPortlet,
)
from lfs.theme.tests.test_product_images import png

PORTLET_CLASSES = {
    "forsale": "forsale-products-portlet",
    "latest": "latest-products-portlet",
    "featured": "featured-products-portlet",
    "topseller": "topseller-portlet",
    "recent": "recent-products-portlet",
    "related": "related-products-portlet",
}


@pytest.fixture
def boards(db, settings, tmp_path):
    """Fences, a category that shows its subcategories (not products), and its subcategory Boards, which holds the
    products. A portlet on Fences thus stands on a page whose own content has no products."""
    settings.MEDIA_ROOT = tmp_path
    cache.clear()
    call_command("loaddata", "lfs_shop.xml", verbosity=0)
    fences = Category.objects.create(name="Fences", slug="fences", template=1)
    yield Category.objects.create(name="Boards", slug="boards", parent=fences)
    cache.clear()


def add_board(category: Category, number: int, image: bool = True, **fields: object) -> Product:
    """Add an active board for 10.00 to ``category``, by default with an image, and make it featured and a
    topseller."""
    product = Product.objects.create(name=f"Board {number}", slug=f"board-{number}", active=True, price=10, **fields)
    if image:
        Image(content=product, title=product.name, position=1).image.save(f"board-{number}.png", png(120, 80))
    category.products.add(product)
    FeaturedProduct.objects.create(product=product, position=number)
    Topseller.objects.create(product=product, position=number)
    return product


def assign(portlet: Portlet, content: object) -> None:
    """Put ``portlet`` into the right slot of ``content``."""
    PortletAssignment.objects.create(slot=Slot.objects.get_or_create(name="Right")[0], content=content, portlet=portlet)


def portlet_html(html: str, kind: str) -> str:
    """Return the portlet of the given kind out of a page."""
    match = re.search(rf'<div class="{PORTLET_CLASSES[kind]} portlet">.*?</aside>', html, re.S)
    assert match, f"no {kind} portlet on the page"
    return match.group(0)


def fences_page(client) -> str:
    return client.get(reverse("lfs_category", kwargs={"slug": "fences"})).content.decode()


def rows(html: str) -> list[str]:
    """Return the product rows of a portlet."""
    return re.findall(r'<a class="portlet-product".*?</a>', html, re.S)


def test_sale_product_shows_the_old_price_struck_through_and_the_sale_price(client, boards):
    """Both prices stood side by side in plain text; nothing told which one the customer pays."""
    add_board(boards, 1, for_sale=True, for_sale_price=8)
    assign(ForsalePortlet.objects.create(), boards.parent)

    (row,) = rows(portlet_html(fences_page(client), "forsale"))

    assert re.search(r'<del class="for-sale-standard-price">\s*10\.00 EUR\s*</del>', row)
    assert re.search(r'<strong class="for-sale-price">\s*8\.00 EUR\*\s*</strong>', row)


def test_product_not_for_sale_shows_its_price_only(client, boards):
    add_board(boards, 1)
    assign(LatestPortlet.objects.create(), boards.parent)

    (row,) = rows(portlet_html(fences_page(client), "latest"))

    assert re.search(r'<span class="standard-price">\s*10\.00 EUR\*\s*</span>', row)
    assert "<del" not in row


def test_row_shows_name_and_thumbnail_and_links_to_the_product(client, boards):
    add_board(boards, 1)
    assign(LatestPortlet.objects.create(), boards.parent)

    (row,) = rows(portlet_html(fences_page(client), "latest"))

    assert f'href="{reverse("lfs_product", kwargs={"slug": "board-1"})}"' in row
    assert re.search(r'<span class="portlet-product-name">\s*Board 1\s*</span>', row)
    assert re.search(r'<img [^>]*src="[^"]*board-1\.100x100\.png"', row)


def test_product_without_image_shows_a_placeholder(client, boards):
    """Without an image the row had no thumbnail, so names and prices did not line up with the other rows."""
    add_board(boards, 1, image=False)
    add_board(boards, 2)
    assign(LatestPortlet.objects.create(), boards.parent)

    without, with_image = sorted(rows(portlet_html(fences_page(client), "latest")), key=lambda r: "Board 2" in r)

    assert "portlet-product-placeholder" in without and "<img" not in without
    assert "portlet-product-placeholder" not in with_image and "<img" in with_image


def test_variants_with_cheapest_prices_show_the_from_price_of_the_category_view(client, boards):
    """The portlet showed the price field of the shown variant, the category view the cheapest price with "from"."""
    shirt = Product.objects.create(
        name="Shirt",
        slug="shirt",
        active=True,
        sub_type=PRODUCT_WITH_VARIANTS,
        category_variant=CATEGORY_VARIANT_CHEAPEST_PRICES,
    )
    boards.products.add(shirt)
    for number, price in ((1, 30), (2, 20)):
        Product.objects.create(
            name=f"Shirt {number}",
            slug=f"shirt-{number}",
            active=True,
            sub_type=VARIANT,
            parent=shirt,
            price=price,
            active_price=True,
            variant_position=number,
        )
    assign(LatestPortlet.objects.create(), boards.parent)

    (row,) = rows(portlet_html(fences_page(client), "latest"))

    assert re.search(r"from</span>\s*<span class=\"standard-price\">\s*20\.00 EUR\*", row)


def test_vat_note_stands_once_below_the_rows(client, boards):
    """The note under every product repeated the same text three times in a narrow column."""
    for number in (1, 2, 3):
        add_board(boards, number, for_sale=True, for_sale_price=8)
    assign(ForsalePortlet.objects.create(), boards.parent)

    html = portlet_html(fences_page(client), "forsale")

    assert len(rows(html)) == 3
    assert html.count("*inc. VAT") == 1
    assert html.index("*inc. VAT") > html.rindex('<a class="portlet-product"')


def test_vat_note_names_both_when_the_products_differ(client, boards):
    """A product with a net price calculator shows its price without VAT; one note for both would be wrong for one."""
    add_board(boards, 1)
    add_board(boards, 2, price_calculator="lfs.net_price.calculator.NetPriceCalculator")
    assign(LatestPortlet.objects.create(), boards.parent)

    html = portlet_html(fences_page(client), "latest")

    assert html.count("*inc. VAT") == 1 and html.count("*exc. VAT") == 1


def test_topseller_shows_the_prices(client, boards):
    """The topseller portlet showed only the names."""
    add_board(boards, 1)
    assign(TopsellerPortlet.objects.create(), boards.parent)

    html = portlet_html(fences_page(client), "topseller")

    (row,) = rows(html)
    assert "10.00 EUR*" in row
    assert html.count("*inc. VAT") == 1


def test_slideshow_keeps_its_own_markup(client, boards):
    add_board(boards, 1, for_sale=True, for_sale_price=8)
    assign(ForsalePortlet.objects.create(slideshow=True), boards.parent)

    html = portlet_html(fences_page(client), "forsale")

    assert "products-wrapper slideshow" in html
    assert not rows(html)


def recent_page(client, products: list[Product]) -> str:
    """Return the Fences page for a visitor who has looked at ``products``."""
    session = client.session
    session["RECENT_PRODUCTS"] = [p.slug for p in products]
    session.save()
    return fences_page(client)


def test_recent_products_show_rows_with_prices(client, boards):
    products = [add_board(boards, 1), add_board(boards, 2, image=False)]
    assign(RecentProductsPortlet.objects.create(), boards.parent)

    html = portlet_html(recent_page(client, products), "recent")

    assert [re.search(r"Board \d", r).group(0) for r in rows(html)] == ["Board 1", "Board 2"]
    assert all("10.00 EUR*" in r for r in rows(html))


def test_related_products_show_rows_with_prices(client, boards):
    fence = add_board(boards, 0)
    fence.related_products.add(add_board(boards, 1), add_board(boards, 2, image=False))
    assign(RelatedProductsPortlet.objects.create(), fence)

    html = portlet_html(client.get(reverse("lfs_product", kwargs={"slug": "board-0"})).content.decode(), "related")

    assert sorted(re.search(r"Board \d", r).group(0) for r in rows(html)) == ["Board 1", "Board 2"]
    assert all("10.00 EUR*" in r for r in rows(html))


def count_queries(client, url: str) -> int:
    """Return the number of queries of a request for ``url`` with an empty cache."""
    cache.clear()
    with CaptureQueriesContext(connection) as queries:
        response = client.get(url)
    assert response.status_code == 200
    return len(queries)


@pytest.mark.parametrize("kind", ["forsale", "latest", "featured", "topseller"])
def test_queries_do_not_grow_with_the_products_of_the_portlet(client, boards, django_assert_num_queries, kind):
    """Image and price of every row must not cost queries of their own: a portlet of ten products would slow down
    every page it stands on."""
    for number in range(10):
        add_board(boards, number, for_sale=True, for_sale_price=8)
    model = {"forsale": ForsalePortlet, "latest": LatestPortlet, "featured": FeaturedPortlet}.get(
        kind, TopsellerPortlet
    )
    portlet = model.objects.create(limit=2)
    assign(portlet, boards.parent)
    url = reverse("lfs_category", kwargs={"slug": "fences"})
    two = count_queries(client, url)

    portlet.limit = 10
    portlet.save()
    cache.clear()
    assert len(rows(portlet_html(fences_page(client), kind))) == 10
    cache.clear()
    with django_assert_num_queries(two):
        client.get(url)


def test_queries_of_recent_products_do_not_grow(client, boards, settings, django_assert_num_queries):
    products = [add_board(boards, number) for number in range(10)]
    settings.LFS_RECENT_PRODUCTS_LIMIT = 10
    assign(RecentProductsPortlet.objects.create(), boards.parent)
    recent_page(client, products[:2])
    two = count_queries(client, reverse("lfs_category", kwargs={"slug": "fences"}))

    assert len(rows(portlet_html(recent_page(client, products), "recent"))) == 10
    cache.clear()
    with django_assert_num_queries(two):
        client.get(reverse("lfs_category", kwargs={"slug": "fences"}))


def test_queries_of_related_products_do_not_grow(client, boards, django_assert_num_queries):
    few, many = add_board(boards, 100), add_board(boards, 101)
    others = [add_board(boards, number) for number in range(10)]
    few.related_products.add(*others[:2])
    many.related_products.add(*others)
    assign(RelatedProductsPortlet.objects.create(), boards)
    two = count_queries(client, reverse("lfs_product", kwargs={"slug": few.slug}))

    url = reverse("lfs_product", kwargs={"slug": many.slug})
    assert len(rows(portlet_html(client.get(url).content.decode(), "related"))) == 10
    cache.clear()
    with django_assert_num_queries(two):
        client.get(url)


def test_sale_row_shows_the_sale_price_first_and_the_discount_in_whole_percent(client, boards):
    """The old price stood first and nearly as heavy as the sale price; nothing told how much the customer saves."""
    add_board(boards, 1, for_sale=True, for_sale_price=7.6)
    assign(ForsalePortlet.objects.create(), boards.parent)

    (row,) = rows(portlet_html(fences_page(client), "forsale"))

    assert row.index('class="for-sale-price"') < row.index('class="for-sale-standard-price"')
    assert re.search(r'<span class="portlet-product-discount">&minus;24&nbsp;%</span>', row)


def test_sale_price_above_the_standard_price_shows_no_discount(client, boards):
    """A sale price above the standard price would show a negative saving as a discount."""
    add_board(boards, 1, for_sale=True, for_sale_price=12)
    assign(ForsalePortlet.objects.create(), boards.parent)

    (row,) = rows(portlet_html(fences_page(client), "forsale"))

    assert "portlet-product-discount" not in row


@pytest.mark.parametrize("unit", ["Stück", "pcs.", " stk. "])
def test_price_unit_that_counts_pieces_is_left_out(client, boards, unit):
    """The unit "/ Stück" wrapped to a line of its own in the narrow column and told the customer nothing."""
    add_board(boards, 1, price_unit=unit)
    assign(LatestPortlet.objects.create(), boards.parent)

    (row,) = rows(portlet_html(fences_page(client), "latest"))

    assert unit.strip() not in row
    assert "portlet-product-unit" not in row


@pytest.mark.parametrize("unit", ["lfm", "100 Stück", "Paket(e)"])
def test_other_price_units_are_shown(client, boards, unit):
    add_board(boards, 1, price_unit=unit)
    assign(LatestPortlet.objects.create(), boards.parent)

    (row,) = rows(portlet_html(fences_page(client), "latest"))

    assert re.search(rf'<span class="portlet-product-unit">/&nbsp;{re.escape(unit)}</span>', row)
