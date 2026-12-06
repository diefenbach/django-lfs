"""The management's header: it stays at the top of the window while a long page scrolls, carries quick links to the
most used areas (with text on a wide window, icons only on a medium one) and folds into a toggle on a narrow one."""

import re

from playwright.sync_api import Page, expect


def test_header_stays_at_the_top_while_the_page_scrolls(manager_page: Page, shop) -> None:
    manager_page.set_viewport_size({"width": 1280, "height": 300})
    manager_page.goto("/manage/dashboard/")
    header = manager_page.locator("body > nav.navbar")

    manager_page.mouse.wheel(0, 2000)
    manager_page.wait_for_function("window.scrollY > 0")

    assert header.bounding_box()["y"] == 0
    assert header.is_visible()


def test_quick_links_in_the_header_on_a_wide_window(manager_page: Page, shop) -> None:
    manager_page.set_viewport_size({"width": 1300, "height": 800})
    manager_page.goto("/manage/dashboard/")
    quick_links = manager_page.get_by_role("navigation", name="Quick links")

    for name in ("Orders", "Products", "Categories", "Customers", "Reviews"):
        expect(quick_links.get_by_role("link", name=name)).to_be_visible()
        expect(quick_links.get_by_text(name)).to_be_visible()

    quick_links.get_by_role("link", name="Orders").click()
    expect(manager_page).to_have_url(re.compile(r"/manage/(orders|no-orders)"))


def test_quick_links_show_only_icons_on_a_medium_window(manager_page: Page, shop) -> None:
    manager_page.set_viewport_size({"width": 1050, "height": 800})
    manager_page.goto("/manage/dashboard/")
    quick_links = manager_page.get_by_role("navigation", name="Quick links")

    # The name stays the link's accessible name and its tooltip, only the text is hidden.
    expect(quick_links.get_by_role("link", name="Products")).to_be_visible()
    expect(quick_links.get_by_text("Products")).to_be_hidden()


def test_menu_folds_into_a_toggle_on_a_narrow_window(manager_page: Page, shop) -> None:
    manager_page.set_viewport_size({"width": 800, "height": 800})
    manager_page.goto("/manage/dashboard/")
    quick_links = manager_page.get_by_role("navigation", name="Quick links")

    expect(quick_links.get_by_role("link", name="Products")).to_be_hidden()
    manager_page.get_by_role("button", name="Toggle navigation").click()

    expect(quick_links.get_by_role("link", name="Products")).to_be_visible()
    expect(quick_links.get_by_text("Products")).to_be_visible()
