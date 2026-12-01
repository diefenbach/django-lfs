"""Shop start page: the topseller cards."""

from html.parser import HTMLParser

import pytest
from django.core.management import call_command
from django.urls import reverse

from lfs.catalog.models import Product
from lfs.marketing.models import Topseller

VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}


class StretchedLinks(HTMLParser):
    """Collects, for every `a.stretched-link`, whether an ancestor is `position-relative`.

    Without such an ancestor the link's `::after` overlay covers the whole page and swallows clicks on everything
    else, such as the arrows of the carousel.
    """

    def __init__(self) -> None:
        super().__init__()
        self.stack: list[list[str]] = []
        self.contained: list[bool] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        classes = (dict(attrs).get("class") or "").split()
        if tag == "a" and "stretched-link" in classes:
            self.contained.append(any("position-relative" in c for c in self.stack))
        if tag not in VOID:
            self.stack.append(classes)

    def handle_endtag(self, tag: str) -> None:
        if tag not in VOID and self.stack:
            self.stack.pop()


@pytest.fixture
def topseller(db):
    """A shop with one active topseller product."""
    call_command("loaddata", "lfs_shop.xml", verbosity=0)
    product = Product.objects.create(name="Fence", slug="fence", active=True, price=10)
    Topseller.objects.create(product=product, position=1)


def test_topseller_card_link_stays_inside_its_card(client, topseller):
    parser = StretchedLinks()
    parser.feed(client.get(reverse("lfs_shop_view")).content.decode())
    assert parser.contained == [True]
