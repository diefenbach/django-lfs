"""The carousel of the optional lfs_carousel add-on in a real browser, with the theme's CSS and the bundled Swiper.

The add-on is not installed here, so the theme's carousel template is rendered directly and shown in a page that
loads the theme's stylesheet. The theme styles Swiper's arrows; these tests catch a Swiper update whose own rules
override that styling.
"""

from types import SimpleNamespace

import pytest
from django.template.loader import render_to_string
from playwright.sync_api import Browser, Locator, Page

from tests_e2e.conftest import TIMEOUT_MS

IMAGE = (
    "data:image/svg+xml,"
    "%3Csvg xmlns='http://www.w3.org/2000/svg' width='600' height='300'%3E"
    "%3Crect width='600' height='300' fill='%23ccc'/%3E%3C/svg%3E"
)


def slide(title: str) -> SimpleNamespace:
    """A carousel item as the add-on's `carousel_show` tag passes it to the template."""
    image = SimpleNamespace(url=IMAGE, width=600, height=300)
    return SimpleNamespace(image=image, title=title, text="On stock", link="")


@pytest.fixture
def carousel_page(browser: Browser, live_server) -> Page:
    """A desktop-wide page with the theme's stylesheet and a carousel of two slides, after Swiper has started."""
    carousel = render_to_string("lfs_carousel/carousel.html", {"items": [slide("Fences"), slide("Gates")]})
    context = browser.new_context(base_url=live_server.url, viewport={"width": 1280, "height": 900})
    context.set_default_timeout(TIMEOUT_MS)
    page = context.new_page()
    page.goto("/static/lfs_theme/css/lfs_theme.css")  # gives the page the live server's origin for the static files
    page.set_content(
        f'<!doctype html><html><head><base href="{live_server.url}/">'
        '<link rel="stylesheet" href="/static/lfs_theme/css/lfs_theme.css"></head>'
        f"<body>{carousel}</body></html>",
        wait_until="load",
    )
    page.wait_for_selector(".carousel.swiper-initialized")
    yield page
    context.close()


def box(locator: Locator) -> dict[str, float]:
    """The bounding box of the element, which must be visible."""
    result = locator.bounding_box()
    assert result is not None
    return result


def test_arrows_are_centred_on_the_card(carousel_page: Page) -> None:
    card = box(carousel_page.locator(".swiper-slide-active"))
    for selector in (".swiper-button-prev", ".swiper-button-next"):
        arrow = box(carousel_page.locator(selector))
        assert arrow["width"] == arrow["height"] == 40
        assert abs((arrow["y"] + arrow["height"] / 2) - (card["y"] + card["height"] / 2)) <= 1


def test_arrows_sit_inside_the_card_edges(carousel_page: Page) -> None:
    carousel = box(carousel_page.locator(".carousel"))
    prev = box(carousel_page.locator(".swiper-button-prev"))
    next_ = box(carousel_page.locator(".swiper-button-next"))
    assert prev["x"] - carousel["x"] == 12
    assert (carousel["x"] + carousel["width"]) - (next_["x"] + next_["width"]) == 12


def test_arrow_icon_is_small_inside_its_round_button(carousel_page: Page) -> None:
    icon = box(carousel_page.locator(".swiper-button-next svg"))
    assert icon["height"] == 16
