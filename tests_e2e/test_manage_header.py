"""The management's header: it stays at the top of the window while a long page scrolls, carries quick links to the
most used areas (icons only while the menus stand in one row, with text in the toggle of a narrow window) and fits
into the window at every width."""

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
    manager_page.set_viewport_size({"width": 1800, "height": 800})
    manager_page.goto("/manage/dashboard/")
    quick_links = manager_page.get_by_role("navigation", name="Quick links")

    # On a wide window there is room for the names next to the icons.
    for name in ("Orders", "Products", "Categories"):
        expect(quick_links.get_by_role("link", name=name)).to_be_visible()
        expect(quick_links.get_by_text(name)).to_be_visible()
    header = manager_page.locator("body > nav.navbar")
    expect(header.get_by_text("Go to shop", exact=True)).to_be_visible()
    expect(header.get_by_text("Help", exact=True)).to_be_visible()
    expect(header.get_by_role("button", name="manager")).to_contain_text("manager")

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


@pytest.mark.parametrize("language", ["en", "de"])
def test_the_header_fits_into_the_window_at_every_width(manager_page: Page, shop, settings, language: str) -> None:
    settings.LANGUAGE_CODE = language
    shop.name = "Gartenhaus & Co – Holz für Haus und Garten"  # long, so it takes all the room it may
    shop.save()
    manager_page.goto("/manage/dashboard/")
    for width in range(992, 1921, 8):
        manager_page.set_viewport_size({"width": width, "height": 800})
        user_menu = manager_page.locator("body > nav.navbar .dropdown-menu-end").locator("..")
        right = user_menu.evaluate("element => element.getBoundingClientRect().right")
        overflow = manager_page.evaluate("document.documentElement.scrollWidth - window.innerWidth")
        assert (overflow, right <= width) == (0, True), f"the header reaches out of a window {width} pixels wide"
        wrapped = manager_page.evaluate(
            """() => {
                // The lines a link's visible text takes: the distinct tops of the boxes of its text (not the screen reader's).
                const lines = link => {
                    const walker = document.createTreeWalker(link, NodeFilter.SHOW_TEXT);
                    const tops = new Set();
                    while (walker.nextNode()) {
                        if (walker.currentNode.parentElement.closest('.visually-hidden')) continue;
                        const range = document.createRange();
                        range.selectNodeContents(walker.currentNode);
                        for (const box of range.getClientRects()) if (box.width > 1) tops.add(Math.round(box.top));
                    }
                    return tops.size;
                };
                const links = [...document.querySelectorAll('body > nav.navbar .nav-link')].filter(link => link.offsetParent);
                return links.filter(link => lines(link) > 1).map(link => link.textContent.trim());
            }"""
        )
        assert wrapped == [], f"names break into two lines in a window {width} pixels wide: {wrapped}"


def test_go_to_shop_and_the_user_menu_keep_their_names_as_icons(manager_page: Page, shop) -> None:
    manager_page.set_viewport_size({"width": 1300, "height": 800})
    manager_page.goto("/manage/dashboard/")
    header = manager_page.locator("body > nav.navbar")

    expect(header.get_by_role("link", name="Go to shop (opens in a new tab)")).to_be_visible()
    expect(header.get_by_role("button", name="manager")).to_be_visible()
    expect(header.get_by_text("Go to shop", exact=True)).to_be_hidden()


def test_management_has_its_own_colours_not_those_of_the_shop_theme(manager_page: Page, shop) -> None:
    """The management looks the same in every shop, in its own colours: a pine header and footer, and pine as the
    accent of buttons and links, whatever colours the shop's theme uses."""
    manager_page.goto("/manage/dashboard/")

    header = manager_page.locator("body > nav.navbar")
    assert header.evaluate("el => getComputedStyle(el).backgroundColor") == "rgb(18, 51, 46)"
    footer = manager_page.locator("body > footer")
    assert footer.evaluate("el => getComputedStyle(el).backgroundColor") == "rgb(18, 51, 46)"
    primary = manager_page.evaluate("getComputedStyle(document.documentElement).getPropertyValue('--bs-primary')")
    assert primary.strip().lower() == "#12332e"


@pytest.mark.parametrize("width", [1300, 1800])  # icons only, and icons with their names
def test_header_icons_stand_level_with_the_menus(manager_page: Page, shop, width: int) -> None:
    manager_page.set_viewport_size({"width": width, "height": 800})
    manager_page.goto("/manage/dashboard/")

    middles = manager_page.evaluate(
        """() => {
            const middle = element => { const box = element.getBoundingClientRect(); return (box.top + box.bottom) / 2; };
            const header = document.querySelector('body > nav.navbar');
            const dashboard = [...header.querySelectorAll('.nav-link')].find(link => link.textContent.trim() === 'Dashboard');
            return {menus: middle(dashboard), icons: [...header.querySelectorAll('.nav-link > .bi')].map(middle)};
        }"""
    )
    assert middles["icons"], "no icons in the header"
    assert all(abs(icon - middles["menus"]) <= 1 for icon in middles["icons"]), middles


def test_quick_links_label_stands_on_the_line_of_the_links(manager_page: Page, shop) -> None:
    """The smaller label "Quick links:" shares the baseline of the links next to it instead of floating above it."""
    manager_page.set_viewport_size({"width": 1800, "height": 800})
    manager_page.goto("/manage/dashboard/")

    baselines = manager_page.evaluate(
        """() => {
            const baseline = element => {
                const marker = document.createElement('span');
                marker.style.cssText = 'display: inline-block; width: 0; height: 0';
                element.appendChild(marker);
                const y = marker.getBoundingClientRect().top;
                marker.remove();
                return y;
            };
            const quickLinks = document.querySelector('nav[aria-label="Quick links"]');
            return {label: baseline(quickLinks.querySelector('.navbar-text')),
                    link: baseline(quickLinks.querySelector('.nav-link span'))};
        }"""
    )
    assert abs(baselines["label"] - baselines["link"]) <= 0.25, baselines
