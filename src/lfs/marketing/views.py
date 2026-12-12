"""Shop pages of the marketing app."""

from typing import TypedDict

from django.http import HttpRequest, HttpResponse
from django.shortcuts import render

from lfs.catalog.models import Product
from lfs.core.fields.thumbs import ImageWithThumbsFieldFile
from lfs.marketing.utils import get_topseller

# How many topsellers the page shows at most.
TOPSELLER_PAGE_LIMIT = 24


class ProductCard(TypedDict):
    """What the product grid of a category (``lfs/catalog/categories/product/default.html``) shows of a product."""

    obj: Product
    slug: str
    name: str
    image: ImageWithThumbsFieldFile | None
    price_includes_tax: bool


def _product_card(request: HttpRequest, product: Product) -> ProductCard:
    """A product with variants shows its default variant, as in a category."""
    if product.is_product_with_variants():
        product = product.get_default_variant() or product
    image = product.get_image()
    return {
        "obj": product,
        "slug": product.slug,
        "name": product.get_name(),
        "image": image.image if image else None,
        "price_includes_tax": product.price_includes_tax(request),
    }


def topseller_view(request: HttpRequest, template_name: str = "lfs/marketing/topseller.html") -> HttpResponse:
    """Show the shop's topsellers as product cards: the explicit topsellers of active products in their order, the
    same ones the topseller portlet shows outside of categories, at most ``TOPSELLER_PAGE_LIMIT``."""
    products = [_product_card(request, product) for product in get_topseller(TOPSELLER_PAGE_LIMIT)]
    # The product grid expects rows of products; one row is enough, the grid wraps the cards itself.
    return render(request, template_name, {"products": [products] if products else []})
