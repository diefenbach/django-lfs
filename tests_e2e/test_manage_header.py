"""The management's header with its menu stays at the top of the window while a long page scrolls."""

from playwright.sync_api import Page


def test_header_stays_at_the_top_while_the_page_scrolls(manager_page: Page, shop) -> None:
    manager_page.set_viewport_size({"width": 1280, "height": 300})
    manager_page.goto("/manage/dashboard/")
    header = manager_page.locator("body > nav.navbar")

    manager_page.mouse.wheel(0, 2000)
    manager_page.wait_for_function("window.scrollY > 0")

    assert header.bounding_box()["y"] == 0
    assert header.is_visible()
