"""The management's header: it stays at the top of the window while a long page scrolls, carries quick links to the
most used areas (with text on a wide window, icons only on a medium one) and folds into a toggle on a narrow one."""

import re

import pytest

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

    for name in ("Orders", "Products", "Categories"):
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


def test_help_and_user_menu_stand_at_the_right_edge(manager_page: Page, shop) -> None:
    manager_page.set_viewport_size({"width": 1300, "height": 800})
    manager_page.goto("/manage/dashboard/")
    help_link = manager_page.get_by_role("link", name=re.compile("^Help"))
    user_menu = manager_page.get_by_role("button", name="manager")
    last_quick_link = manager_page.get_by_role("navigation", name="Quick links").get_by_role("link", name="Categories")

    expect(help_link).to_be_visible()
    expect(help_link).to_have_attribute("target", "_blank")
    expect(user_menu).to_be_visible()
    # Right of the quick links, with the user menu last, at the right edge of the header.
    assert help_link.bounding_box()["x"] > last_quick_link.bounding_box()["x"]
    assert user_menu.bounding_box()["x"] > help_link.bounding_box()["x"]
    user_box = user_menu.bounding_box()
    assert user_box["x"] + user_box["width"] > 1300 - 60


def test_help_shows_only_its_icon_on_a_medium_window(manager_page: Page, shop) -> None:
    manager_page.set_viewport_size({"width": 1050, "height": 800})
    manager_page.goto("/manage/dashboard/")

    expect(manager_page.get_by_role("link", name=re.compile("^Help"))).to_be_visible()
    expect(manager_page.locator("body > nav.navbar").get_by_text("Help", exact=True)).to_be_hidden()


def test_logout_from_the_user_menu_logs_the_manager_out(manager_page: Page, shop) -> None:
    manager_page.set_viewport_size({"width": 1300, "height": 800})
    manager_page.goto("/manage/dashboard/")

    manager_page.get_by_role("button", name="manager").click()
    manager_page.get_by_role("button", name="Logout").click()

    expect(manager_page.get_by_text("You have been logged out.")).to_be_visible()
    manager_page.goto("/manage/dashboard/")
    expect(manager_page).to_have_url(re.compile(r"/login/\?next=/manage/dashboard/$"))


@pytest.mark.parametrize("width", [1000, 1300])  # 1000: just wide enough for the menus, the header is full
def test_header_names_the_shop_before_the_menus(manager_page: Page, shop, width: int) -> None:
    shop.name = "Gartenhaus & Co"
    shop.save()
    manager_page.set_viewport_size({"width": width, "height": 800})
    manager_page.goto("/manage/dashboard/")
    header = manager_page.locator("body > nav.navbar")

    shop_name = header.get_by_text("Gartenhaus & Co", exact=True)
    expect(shop_name).to_be_visible()
    dashboard = header.get_by_role("link", name="Dashboard", exact=True)
    assert shop_name.bounding_box()["x"] < dashboard.bounding_box()["x"]


def test_header_names_the_shop_on_a_narrow_window(manager_page: Page, shop) -> None:
    shop.name = "Gartenhaus & Co"
    shop.save()
    manager_page.set_viewport_size({"width": 500, "height": 800})
    manager_page.goto("/manage/dashboard/")

    # The menus fold into the toggle; the shop's name stays in sight.
    expect(manager_page.locator("body > nav.navbar").get_by_text("Gartenhaus & Co", exact=True)).to_be_visible()
