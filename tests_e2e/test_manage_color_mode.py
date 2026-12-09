"""The management's colour mode: it follows the system's light or dark mode until the manager picks Light or Dark in
the user menu, keeps that choice in the browser across pages and reloads, is set before the page first paints (no
light flash on a dark page)."""

from playwright.sync_api import Page, expect


def theme(page: Page) -> str | None:
    return page.evaluate("document.documentElement.getAttribute('data-bs-theme')")


def choose(page: Page, mode: str) -> None:
    page.get_by_role("button", name="manager").click()
    page.get_by_role("button", name=mode, exact=True).click()


def test_a_chosen_mode_applies_at_once_and_survives_a_reload(manager_page: Page, shop) -> None:
    manager_page.emulate_media(color_scheme="light")
    manager_page.goto("/manage/dashboard/")
    assert theme(manager_page) == "light"

    choose(manager_page, "Dark")
    assert theme(manager_page) == "dark"
    manager_page.reload()
    assert theme(manager_page) == "dark"
    # Another page of the management keeps it too.
    manager_page.goto("/manage/categories")
    assert theme(manager_page) == "dark"

    choose(manager_page, "Light")
    manager_page.reload()
    assert theme(manager_page) == "light"


def test_the_menu_marks_the_chosen_mode(manager_page: Page, shop) -> None:
    manager_page.goto("/manage/dashboard/")
    manager_page.get_by_role("button", name="manager").click()
    expect(manager_page.get_by_role("button", name="System", exact=True)).to_have_attribute("aria-pressed", "true")
    expect(manager_page.get_by_role("button", name="Dark", exact=True)).to_have_attribute("aria-pressed", "false")

    manager_page.get_by_role("button", name="Dark", exact=True).click()
    manager_page.reload()
    manager_page.get_by_role("button", name="manager").click()
    expect(manager_page.get_by_role("button", name="Dark", exact=True)).to_have_attribute("aria-pressed", "true")
    expect(manager_page.get_by_role("button", name="System", exact=True)).to_have_attribute("aria-pressed", "false")


def test_without_a_choice_the_mode_follows_the_system(manager_page: Page, shop) -> None:
    manager_page.emulate_media(color_scheme="dark")
    manager_page.goto("/manage/dashboard/")
    assert theme(manager_page) == "dark"

    # A change of the system's mode while the page is open.
    manager_page.emulate_media(color_scheme="light")
    manager_page.wait_for_function("document.documentElement.getAttribute('data-bs-theme') === 'light'")


def test_system_forgets_the_choice_and_follows_the_system_again(manager_page: Page, shop) -> None:
    manager_page.emulate_media(color_scheme="dark")
    manager_page.goto("/manage/dashboard/")
    choose(manager_page, "Light")
    assert theme(manager_page) == "light"

    choose(manager_page, "System")
    assert theme(manager_page) == "dark"
    manager_page.reload()
    assert theme(manager_page) == "dark"


def test_a_chosen_mode_wins_over_the_system(manager_page: Page, shop) -> None:
    manager_page.emulate_media(color_scheme="dark")
    manager_page.goto("/manage/dashboard/")
    choose(manager_page, "Light")

    # The system changes while the page is open (the counter listens after the page's own listener), and again on
    # the next load.
    manager_page.evaluate(
        "window.schemeChanges = 0; matchMedia('(prefers-color-scheme: dark)')"
        ".addEventListener('change', () => window.schemeChanges++)"
    )
    manager_page.emulate_media(color_scheme="light")
    manager_page.wait_for_function("window.schemeChanges === 1")
    manager_page.emulate_media(color_scheme="dark")
    manager_page.wait_for_function("window.schemeChanges === 2")
    assert theme(manager_page) == "light"
    manager_page.reload()
    assert theme(manager_page) == "light"


def test_an_unknown_stored_value_follows_the_system(manager_page: Page, shop) -> None:
    manager_page.emulate_media(color_scheme="dark")
    manager_page.goto("/manage/dashboard/")
    manager_page.evaluate("localStorage.setItem('lfs-manage-theme', 'purple')")

    manager_page.reload()

    assert theme(manager_page) == "dark"


def test_the_mode_is_set_before_the_page_paints(manager_page: Page, shop) -> None:
    """The mode must be on <html> before the body exists; set later, a dark page would first show light."""
    manager_page.emulate_media(color_scheme="dark")
    manager_page.add_init_script(
        """
        new MutationObserver((records, observer) => {
            if (document.body) {
                window.themeWhenBodyAppeared = document.documentElement.getAttribute('data-bs-theme');
                observer.disconnect();
            }
        }).observe(document, {childList: true, subtree: true});
        """
    )

    manager_page.goto("/manage/dashboard/")

    assert manager_page.evaluate("window.themeWhenBodyAppeared") == "dark"

