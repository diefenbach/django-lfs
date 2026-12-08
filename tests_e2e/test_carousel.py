"""The carousel of the optional lfs_carousel add-on in a real browser, with the theme's CSS and the bundled Swiper.

The add-on is not installed here, so the theme's carousel template is rendered directly and shown in a page that
loads the theme's stylesheet. The theme places Swiper's arrows and bullets itself; these tests also catch a Swiper
update whose own rules override that.
"""

from collections.abc import Callable, Iterator
from types import SimpleNamespace

import pytest
from django.template.loader import render_to_string
from django.utils import translation
from playwright.sync_api import Browser, Locator, Page

from tests_e2e.conftest import TIMEOUT_MS

IMAGE = (
    "data:image/svg+xml,"
    "%3Csvg xmlns='http://www.w3.org/2000/svg' width='600' height='300'%3E"
    "%3Crect width='600' height='300' fill='%23ccc'/%3E%3C/svg%3E"
)
SHORT_TEXT = "On stock"
LONG_TEXT = "<p>" + "Larch fences in many heights and widths, as finished panels or as boards and rails. " * 15 + "</p>"
DESKTOP = {"width": 1280, "height": 900}
PHONE = {"width": 390, "height": 844}


def slide(title: str, text: str = SHORT_TEXT) -> SimpleNamespace:
    """A carousel item as the add-on's `carousel_show` tag passes it to the template."""
    image = SimpleNamespace(url=IMAGE, width=600, height=300)
    return SimpleNamespace(image=image, title=title, text=text, link="")


@pytest.fixture
def open_carousel(browser: Browser, live_server) -> Iterator[Callable[..., Page]]:
    """Opens a page with the theme's stylesheet and a carousel of a short and a long slide, after Swiper started.

    Autoplay is stopped unless `autoplay` is set, so it cannot change the slide while a test looks at one; with
    `autoplay` the page runs on Playwright's clock, which the test moves on with `page.clock.run_for`.
    """
    contexts = []

    def open_(
        viewport: dict[str, int] = DESKTOP,
        reduced_motion: str = "no-preference",
        language: str = "en",
        autoplay: bool = False,
    ) -> Page:
        with translation.override(language):
            carousel = render_to_string(
                "lfs_carousel/carousel.html", {"items": [slide("Fences"), slide("Gates", LONG_TEXT)]}
            )
        context = browser.new_context(base_url=live_server.url, viewport=viewport, reduced_motion=reduced_motion)
        contexts.append(context)
        context.set_default_timeout(TIMEOUT_MS)
        page = context.new_page()
        if autoplay:
            page.clock.install()
        page.goto("/static/lfs_theme/css/lfs_theme.css")  # gives the page the live server's origin for the static files
        page.set_content(
            f'<!doctype html><html><head><base href="{live_server.url}/">'
            '<link rel="stylesheet" href="/static/lfs_theme/css/lfs_theme.css"></head>'
            f"<body>{carousel}</body></html>",
            wait_until="load",
        )
        page.wait_for_selector(".carousel.swiper-initialized")
        if not autoplay:
            page.evaluate("document.querySelector('.carousel').swiper.autoplay.stop()")
        return page

    yield open_
    for context in contexts:
        context.close()


def box(locator: Locator) -> dict[str, float]:
    """The bounding box of the element, which must be visible."""
    result = locator.bounding_box()
    assert result is not None
    return result


def active_index(page: Page) -> int:
    """The number of the shown slide, counted from 0."""
    return page.evaluate("document.querySelector('.carousel').swiper.realIndex")


@pytest.mark.parametrize("viewport", [DESKTOP, PHONE], ids=["desktop", "phone"])
def test_arrows_sit_left_and_right_of_the_bullets_in_a_centred_row_below_the_card(
    open_carousel: Callable[..., Page], viewport: dict[str, int]
) -> None:
    page = open_carousel(viewport)
    card = box(page.locator(".swiper-slide-active"))
    prev = box(page.locator(".swiper-button-prev"))
    bullets = box(page.locator(".swiper-pagination"))
    next_ = box(page.locator(".swiper-button-next"))

    assert prev["width"] == prev["height"] == next_["width"] == next_["height"] == 40
    assert prev["y"] > card["y"] + card["height"]
    assert prev["x"] + prev["width"] < bullets["x"]
    assert bullets["x"] + bullets["width"] < next_["x"]
    for control in (prev, next_):
        assert abs((control["y"] + control["height"] / 2) - (bullets["y"] + bullets["height"] / 2)) <= 1
    row_centre = (prev["x"] + next_["x"] + next_["width"]) / 2
    assert abs(row_centre - (card["x"] + card["width"] / 2)) <= 1


def test_arrows_change_the_slide_on_a_phone(open_carousel: Callable[..., Page]) -> None:
    page = open_carousel(PHONE)
    page.locator(".swiper-button-next").click()
    page.wait_for_function("document.querySelector('.carousel').swiper.realIndex === 1")
    page.locator(".swiper-button-prev").click()
    page.wait_for_function("document.querySelector('.carousel').swiper.realIndex === 0")
    assert active_index(page) == 0


def test_arrow_icon_is_small_inside_its_round_button(open_carousel: Callable[..., Page]) -> None:
    icon = box(open_carousel().locator(".swiper-button-next svg"))
    assert icon["height"] == 14


def test_on_a_phone_the_carousel_is_as_high_as_the_shown_slide(open_carousel: Callable[..., Page]) -> None:
    page = open_carousel(PHONE)
    wrapper = page.locator(".carousel .swiper-wrapper")
    short_height = box(wrapper)["height"]
    assert short_height == box(page.locator(".swiper-slide-active"))["height"]

    page.locator(".swiper-button-next").click()
    page.wait_for_function("document.querySelector('.carousel').swiper.realIndex === 1")
    page.wait_for_timeout(400)  # Swiper animates the height
    long_height = box(wrapper)["height"]
    assert long_height == box(page.locator(".swiper-slide-active"))["height"]
    assert long_height > short_height + 50


def test_on_a_desktop_all_slides_are_as_high_as_the_highest(open_carousel: Callable[..., Page]) -> None:
    page = open_carousel(DESKTOP)
    heights = [box(slide_)["height"] for slide_ in page.locator(".carousel .swiper-slide").all()]
    assert heights[0] == heights[1]

    page.locator(".swiper-button-next").click()
    page.wait_for_function("document.querySelector('.carousel').swiper.realIndex === 1")
    assert [box(slide_)["height"] for slide_ in page.locator(".carousel .swiper-slide").all()] == heights


def test_autoplay_pauses_while_the_pointer_is_on_the_carousel(open_carousel: Callable[..., Page]) -> None:
    page = open_carousel(autoplay=True)
    page.locator(".swiper-slide-active .slide-text").hover()
    page.clock.run_for(12_000)
    assert active_index(page) == 0

    page.mouse.move(0, 0)
    page.clock.run_for(6_000)
    assert active_index(page) == 1


def test_autoplay_pauses_while_the_keyboard_focus_is_in_the_carousel(open_carousel: Callable[..., Page]) -> None:
    page = open_carousel(autoplay=True)
    page.mouse.move(0, 0)
    page.locator(".swiper-pagination-bullet").first.focus()
    page.clock.run_for(12_000)
    assert active_index(page) == 0

    page.locator("body").evaluate("body => document.activeElement.blur()")
    page.clock.run_for(6_000)
    assert active_index(page) == 1


def test_autoplay_is_off_for_visitors_who_prefer_reduced_motion(open_carousel: Callable[..., Page]) -> None:
    page = open_carousel(reduced_motion="reduce", autoplay=True)
    assert page.evaluate("document.querySelector('.carousel').swiper.autoplay.running") is False


def test_screen_reader_labels_are_in_the_shops_language(open_carousel: Callable[..., Page]) -> None:
    page = open_carousel(language="de")
    assert page.locator(".swiper-button-next").get_attribute("aria-label") == "Nächstes Bild"
    assert page.locator(".swiper-button-prev").get_attribute("aria-label") == "Vorheriges Bild"
    assert page.locator(".swiper-pagination-bullet").nth(1).get_attribute("aria-label") == "Zu Bild 2"
    assert page.locator(".swiper-slide-active").get_attribute("aria-label") == "1 von 2"
