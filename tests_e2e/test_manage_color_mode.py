"""The management's colour mode: it follows the system's light or dark mode until the manager picks Light or Dark in
the user menu, keeps that choice in the browser across pages and reloads, is set before the page first paints (no
light flash on a dark page), keeps buttons and links readable in dark mode, and gives the text editors their dark
skin."""

from playwright.sync_api import Locator, Page, expect

from lfs.catalog.models import Category


def theme(page: Page) -> str | None:
    return page.evaluate("document.documentElement.getAttribute('data-bs-theme')")


def mode_button(page: Page, mode: str) -> Locator:
    """The button of a colour mode in the user menu (the main menu has a group "System" too)."""
    return page.locator("ul.dropdown-menu-end").get_by_role("button", name=mode, exact=True)


def choose(page: Page, mode: str) -> None:
    page.get_by_role("button", name="manager").click()
    mode_button(page, mode).click()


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
    expect(mode_button(manager_page, "System")).to_have_attribute("aria-pressed", "true")
    expect(mode_button(manager_page, "Dark")).to_have_attribute("aria-pressed", "false")

    mode_button(manager_page, "Dark").click()
    manager_page.reload()
    manager_page.get_by_role("button", name="manager").click()
    expect(mode_button(manager_page, "Dark")).to_have_attribute("aria-pressed", "true")
    expect(mode_button(manager_page, "System")).to_have_attribute("aria-pressed", "false")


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


def contrast(page: Page, foreground: str, background: str) -> float:
    """The WCAG contrast ratio of two computed CSS colours."""
    return page.evaluate(
        """([a, b]) => {
            const luminance = (colour) => {
                const [r, g, b] = colour.match(/[\\d.]+/g).slice(0, 3).map((v) => {
                    v = Number(v) / 255;
                    return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4);
                });
                return 0.2126 * r + 0.7152 * g + 0.0722 * b;
            };
            const [x, y] = [luminance(a), luminance(b)];
            return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05);
        }""",
        [foreground, background],
    )


def test_buttons_and_links_stay_readable_in_dark_mode(manager_page: Page, shop) -> None:
    manager_page.emulate_media(color_scheme="dark")
    manager_page.goto("/manage/dashboard/")
    assert theme(manager_page) == "dark"
    colours = manager_page.evaluate(
        """() => {
            const button = document.createElement('button');
            button.className = 'btn btn-primary';
            button.textContent = 'Save';
            const link = document.createElement('a');
            link.href = '#';
            link.textContent = 'Products';
            const container = document.querySelector('.container-fluid');
            container.append(button, link);
            const style = (element) => getComputedStyle(element);
            return {
                page: style(document.body).backgroundColor,
                buttonText: style(button).color,
                buttonBackground: style(button).backgroundColor,
                link: style(link).color,
            };
        }"""
    )

    # Text 4.5:1 (WCAG AA); the button itself 3:1 against the page, as a control.
    assert contrast(manager_page, colours["buttonText"], colours["buttonBackground"]) >= 4.5
    assert contrast(manager_page, colours["buttonBackground"], colours["page"]) >= 3
    assert contrast(manager_page, colours["link"], colours["page"]) >= 4.5


def test_light_utility_classes_of_add_ons_follow_dark_mode(manager_page: Page, shop) -> None:
    """Templates of add-ons may still use bg-white, bg-light and text-dark; in dark mode they must not show a light
    box on the dark page or dark text on it."""
    manager_page.emulate_media(color_scheme="dark")
    manager_page.goto("/manage/dashboard/")
    assert theme(manager_page) == "dark"
    colours = manager_page.evaluate(
        """() => {
            const box = (className) => {
                const element = document.createElement('div');
                element.className = className;
                element.textContent = 'Add-on';
                document.querySelector('.container-fluid').append(element);
                return getComputedStyle(element);
            };
            const white = box('bg-white text-dark');
            const light = box('bg-light');
            return {
                page: getComputedStyle(document.body).backgroundColor,
                white: white.backgroundColor,
                whiteText: white.color,
                light: light.backgroundColor,
                lightText: light.color,
            };
        }"""
    )

    assert colours["white"] == colours["page"]
    assert contrast(manager_page, colours["whiteText"], colours["white"]) >= 4.5
    # bg-light stays a shade apart from the page, but dark.
    assert contrast(manager_page, colours["light"], "rgb(255, 255, 255)") >= 4.5
    assert contrast(manager_page, colours["lightText"], colours["light"]) >= 4.5


def test_text_editors_take_the_dark_skin_in_dark_mode(manager_page: Page, shop) -> None:
    decking = Category.objects.create(name="Decking", slug="decking", description="<p>Hard wood.</p>")
    manager_page.emulate_media(color_scheme="dark")
    manager_page.goto(f"/manage/category/{decking.id}/data")
    manager_page.wait_for_function("tinymce.get('id_description') && tinymce.get('id_description').initialized")

    assert manager_page.evaluate("tinymce.get('id_description').options.get('skin')") == "oxide-dark"
    # The text inside the editor is light on dark as well.
    editor_body = manager_page.frame_locator("#id_description_ifr").locator("body")
    expect(editor_body).to_have_text("Hard wood.")
    assert manager_page.evaluate("tinymce.get('id_description').options.get('content_css')") == ["dark"]
