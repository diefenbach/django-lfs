"""Product page: the product view stands inside `.pid`, to which all rules of _product-page.scss are scoped."""

from html.parser import HTMLParser

import pytest
from django.core.management import call_command
from django.urls import reverse
from django.utils import translation

from lfs.catalog.models import Product

VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}


class ProductInline(HTMLParser):
    """Collects, for the element with the id `product-inline`, the classes of all its ancestors."""

    def __init__(self) -> None:
        super().__init__()
        self.stack: list[list[str]] = []
        self.ancestors: list[str] | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = dict(attrs)
        if attributes.get("id") == "product-inline":
            self.ancestors = [c for classes in self.stack for c in classes]
        if tag not in VOID:
            self.stack.append((attributes.get("class") or "").split())

    def handle_endtag(self, tag: str) -> None:
        if tag not in VOID and self.stack:
            self.stack.pop()


@pytest.fixture
def fence(db):
    """An active product."""
    call_command("loaddata", "lfs_shop.xml", verbosity=0)
    Product.objects.create(name="Fence", slug="fence", active=True, price=10)


def test_product_view_stands_inside_pid(client, fence):
    """Without `.pid` none of the product page's styles applied: no price box, small price, stacked variants."""
    parser = ProductInline()
    parser.feed(client.get(reverse("lfs_product", kwargs={"slug": "fence"})).content.decode())

    assert parser.ancestors is not None, "the product page has no #product-inline"
    assert "pid" in parser.ancestors


@pytest.mark.parametrize("language, expected", [("de", "1.021,96 EUR"), ("en", "1,021.96 EUR")])
def test_product_page_groups_the_thousands_of_the_price(client, settings, fence, language, expected):
    settings.LFS_CURRENCY = "EUR"
    Product.objects.create(name="Gate", slug="gate", active=True, price=1021.96)

    with translation.override(language):
        content = client.get(reverse("lfs_product", kwargs={"slug": "gate"})).content.decode()

    assert expected in content
