"""Category page: Open Graph tags, sizes of the product images and the static block below the products."""

import re

from django.urls import reverse

from lfs.theme.tests.test_product_images import png
from lfs.catalog.models import Category, StaticBlock
from lfs.core.models import Shop

BASE = "http://testserver"


def head_meta(html):
    """Return the og:* meta tags of a page as a dict."""
    return dict(re.findall(r'<meta property="(og:[a-z_:]+)" content="([^"]*)"', html))


def render(client, slug):
    response = client.get(reverse("lfs_category", kwargs={"slug": slug}))
    assert response.status_code == 200
    return response.content.decode()


def test_category_has_title_type_and_its_image_for_open_graph(client, categories):
    og = head_meta(render(client, "terraces"))
    assert og["og:title"] == "Wooden terraces"
    assert og["og:type"] == "website"
    assert re.fullmatch(rf"{BASE}/media/images/terraces\w*\.png", og["og:image"])
    assert (og["og:image:width"], og["og:image:height"]) == ("1200", "800")


def test_category_without_image_uses_the_shop_image(client, categories):
    shop = Shop.objects.get()
    shop.image.save("shop.png", png(1200, 630))
    og = head_meta(render(client, "fences"))
    assert og["og:title"] == "Fences"
    assert re.fullmatch(rf"{BASE}/media/\S*shop\w*\.png", og["og:image"])
    assert (og["og:image:width"], og["og:image:height"]) == ("1200", "630")


def test_category_without_image_has_no_og_image_when_the_shop_has_none(client, categories):
    assert "og:image" not in head_meta(render(client, "fences"))


def test_product_tiles_have_the_real_thumbnail_size(client, categories):
    html = render(client, "terraces")
    tile = re.search(r'<div class="product-image[^"]*">\s*(<img[^>]*>)', html).group(1)
    assert 'width="300"' in tile and 'height="225"' in tile
    assert 'alt="Decking board"' in tile


def test_static_block_below_is_set_apart_from_the_products(client, categories):
    """The divider marks where the category's text starts below the products."""
    block = StaticBlock.objects.create(name="Terrace guide", html="<p>How to build your terrace.</p>")
    Category.objects.filter(pk=categories.pk).update(static_block_below=block)

    html = render(client, "terraces")

    below = re.search(r'<div class="container static-block static-block-below">(.*?)</div>', html, re.S)
    assert below.group(1).strip() == "<p>How to build your terrace.</p>"


def test_category_without_static_block_below_has_no_divider(client, categories):
    """Without a block there is no empty container whose line would stand alone under the products."""
    html = render(client, "terraces")

    assert html.count('<div class="container static-block') == 0
