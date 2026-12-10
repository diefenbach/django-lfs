"""Every page of the shop starts its content at the same distance below the header: the breadcrumbs 10 pixels below
it and the content 24 pixels below them (#content's padding in lfs_theme), not a margin of each template's own. A
phone shows no breadcrumbs: there the content starts 24 pixels below the header."""

import pytest
from playwright.sync_api import Page

from lfs.catalog.models import BackInStockSubscription, Category, Product

# The distances of the breadcrumbs from the header and of the first content from the breadcrumbs.
MEASURE = """() => {
  window.scrollTo(0, 0);  // the header is sticky
  const top = e => e.getBoundingClientRect().top;
  const bottom = e => e.getBoundingClientRect().bottom;
  let first = document.querySelector('main#content .container') || document.querySelector('main#content');
  while (first.firstElementChild && first.firstElementChild.getBoundingClientRect().height > 0
         && !/^(H1|H2|P|FORM|TABLE|IMG)$/.test(first.tagName)) first = first.firstElementChild;
  const header = bottom(document.querySelector('header'));
  const crumbs = document.querySelector('#breadcrumbs');
  if (!crumbs.offsetParent) return [null, Math.round(top(first) - header)];
  return [Math.round(top(crumbs) - header), Math.round(top(first) - bottom(crumbs))];
}"""


@pytest.fixture
def pages(rose_bush: Product) -> dict[str, str]:
    """A page of each kind, by name."""
    Category.objects.create(name="Roses", slug="roses").products.add(rose_bush)
    lamp = Product.objects.create(name="Lamp", slug="lamp", price=10, active=True, deliverable=False)
    subscription = BackInStockSubscription.objects.create(product=lamp, email="jane@example.com")
    return {
        "product": "/product/rose-bush/",
        "category": "/category-roses/",
        "cart": "/cart/",
        "login": "/login/",
        "back-in-stock confirm": f"/back-in-stock/confirm/{subscription.token}/",
        "back-in-stock cancel": f"/back-in-stock/unsubscribe/{subscription.token}/",
    }


@pytest.mark.parametrize("width, expected", [(1440, [10, 24]), (390, [None, 24])], ids=["desktop", "phone"])
def test_every_page_starts_its_content_at_the_same_distance_below_the_header(
    visitor_page: Page, pages: dict[str, str], width: int, expected: list[int | None]
) -> None:
    visitor_page.set_viewport_size({"width": width, "height": 900})

    distances = {}
    for name, url in pages.items():
        visitor_page.goto(url)
        distances[name] = visitor_page.evaluate(MEASURE)

    assert distances == {name: expected for name in pages}
