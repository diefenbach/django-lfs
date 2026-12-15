"""The filter cards of the management put Reset on the left and Apply on the right, like Cancel and the primary button
of the save pill and the dialogs."""

from collections.abc import Callable
from html.parser import HTMLParser

import pytest
from django.contrib.contenttypes.models import ContentType
from django.test import Client
from django.urls import reverse
from reviews.models import Review

from lfs.cart.models import Cart
from lfs.catalog.models import Product


class _Controls(HTMLParser):
    """Collects the links and buttons of a page in their order, with their type and text."""

    def __init__(self) -> None:
        super().__init__()
        self.controls: list[tuple[str, str]] = []
        self._open: list[str] | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in ("a", "button"):
            self._open = [dict(attrs).get("type") or tag, ""]

    def handle_endtag(self, tag: str) -> None:
        if tag in ("a", "button") and self._open:
            self.controls.append((self._open[0], " ".join(self._open[1].split())))
            self._open = None

    def handle_data(self, data: str) -> None:
        if self._open:
            self._open[1] += data


def _product(request: pytest.FixtureRequest) -> Product:
    return Product.objects.create(name="Lamp", slug="lamp")


def _review(request: pytest.FixtureRequest) -> Review:
    return Review.objects.create(
        content_type=ContentType.objects.get_for_model(Product), content_id=_product(request).id, score=5
    )


# Every page with a filter card: a function that returns its URL.
PAGES: dict[str, Callable[[pytest.FixtureRequest], str]] = {
    "orders": lambda request: reverse("lfs_manage_orders"),
    "order": lambda request: reverse("lfs_manage_order", args=[request.getfixturevalue("order").id]),
    "carts": lambda request: reverse("lfs_manage_carts"),
    "cart": lambda request: reverse("lfs_manage_cart", args=[Cart.objects.create(session="session").id]),
    "customers": lambda request: reverse("lfs_manage_customers"),
    "customer": lambda request: reverse("lfs_manage_customer", args=[request.getfixturevalue("customer").id]),
    "reviews": lambda request: reverse("lfs_manage_reviews"),
    "review": lambda request: reverse("lfs_manage_review", args=[_review(request).id]),
    "back in stock": lambda request: reverse("lfs_manage_back_in_stock"),
    "products": lambda request: reverse("lfs_manage_products_list"),
    "product": lambda request: reverse("lfs_manage_product_data", args=[_product(request).id]),
}


@pytest.mark.django_db
@pytest.mark.parametrize("page", PAGES.values(), ids=PAGES.keys())
def test_filter_card_has_reset_on_the_left_of_apply(authenticated_client: Client, request, page):
    """Catches a filter card with Apply on the left, and the product overview's "Search" for the same action."""
    parsed = _Controls()
    parsed.feed(authenticated_client.get(page(request)).content.decode())

    reset = [text for _, text in parsed.controls].index("Reset")
    assert parsed.controls[reset + 1] == ("submit", "Apply")
