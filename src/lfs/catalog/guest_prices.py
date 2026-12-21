"""The prices of a product as a guest sees them, for code that runs without a request of the shop (add-ons such as
an MCP server or an API, management commands).

The price calculators need a request: its customer decides the shipping country, and the country the customer tax.
``get_guest_prices`` uses a request of a new guest, who has no customer, no cart and the shop's default country.
"""

from decimal import Decimal
from typing import TypedDict

from django.contrib.auth.models import AnonymousUser
from django.contrib.sessions.backends.base import SessionBase
from django.http import HttpRequest

from lfs.catalog.models import Product


class GuestPrices(TypedDict):
    """The gross prices of a product for a guest in the shop's default country: the standard price, whether it is for
    sale, and the for-sale price (None when it is not for sale). A product with variants has the prices of its
    default variant."""

    price: Decimal
    for_sale: bool
    for_sale_price: Decimal | None


def _guest_request() -> HttpRequest:
    """A request of a guest on their first visit: anonymous, with an empty session that is never saved, so no
    customer or cart is found and the shop's default country applies."""
    request = HttpRequest()
    request.user = AnonymousUser()
    request.session = SessionBase()
    return request


def get_guest_prices(product: Product) -> GuestPrices:
    """Returns the gross prices of ``product`` as a guest in the shop's default country sees them, with the default
    properties of a configurable product, for one piece."""
    request = _guest_request()
    priced = product.get_default_variant() if product.is_product_with_variants() else None
    for_sale = (priced or product).get_for_sale()
    return {
        "price": product.get_standard_price_gross(request),
        "for_sale": for_sale,
        "for_sale_price": product.get_for_sale_price_gross(request) if for_sale else None,
    }
