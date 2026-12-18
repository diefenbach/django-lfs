"""The foot of a management page on a phone and its messages: the footer never covers the save pill or the button
scrolled to, and a message appears below the header instead of over its help and user menu."""

from django.contrib.auth.models import User
from django.urls import reverse
from playwright.sync_api import Page, expect

from lfs.catalog.models import Category
from lfs.voucher.models import VoucherGroup

PHONE = {"width": 390, "height": 844}


def _overlap(page: Page, first: str, second: str) -> float:
    """The height in pixels by which the first visible elements of two selectors overlap on the screen."""
    return page.evaluate(
        """([first, second]) => {
            const a = document.querySelector(first).getBoundingClientRect();
            const b = document.querySelector(second).getBoundingClientRect();
            const horizontal = Math.min(a.right, b.right) - Math.max(a.left, b.left);
            const vertical = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
            return horizontal > 0 && vertical > 0 ? vertical : 0;
        }""",
        [first, second],
    )


def test_footer_does_not_cover_the_save_pill_on_a_phone(manager_page: Page, shop) -> None:
    """On a phone the fixed footer, three lines high there, lay over the save pill and the end of every page."""
    decking = Category.objects.create(name="Decking", slug="decking", meta_title="Old title")
    manager_page.set_viewport_size(PHONE)
    manager_page.goto(f"/manage/category/{decking.id}/seo")
    manager_page.get_by_label("Meta title").fill("New title")
    expect(manager_page.locator(".lfs-action-bar")).to_be_visible()

    manager_page.evaluate("window.scrollTo({top: document.documentElement.scrollHeight, behavior: 'instant'})")

    assert _overlap(manager_page, ".lfs-action-bar", ".lfs-manage-footer") == 0


def test_footer_does_not_cover_the_last_button_of_a_page_on_a_phone(manager_page: Page, shop) -> None:
    """On a phone the fixed footer covered the lowest 70 pixels of the window, and with them the button scrolled to, like
    "Add vouchers" of a voucher group."""
    spring = VoucherGroup.objects.create(name="Spring", creator=User.objects.get(username="manager"))
    manager_page.set_viewport_size(PHONE)
    manager_page.goto(reverse("lfs_manage_voucher_group_vouchers", args=[spring.id]))
    expect(manager_page.get_by_role("button", name="Add vouchers")).to_be_visible()

    # Scrolled until the button just comes into view at the bottom of the window, as when scrolling down to it.
    manager_page.evaluate(
        "document.querySelector('button[name=add_vouchers]').scrollIntoView({block: 'end', behavior: 'instant'})"
    )

    assert _overlap(manager_page, "button[name=add_vouchers]", ".lfs-manage-footer") == 0


def test_a_message_appears_below_the_header(manager_page: Page, shop) -> None:
    """The success message lay over the help and the user menu at the top right."""
    decking = Category.objects.create(name="Decking", slug="decking", meta_title="Old title")
    manager_page.set_viewport_size({"width": 1400, "height": 800})
    manager_page.goto(f"/manage/category/{decking.id}/seo")
    manager_page.get_by_label("Meta title").fill("New title")
    manager_page.locator(".lfs-action-bar").get_by_role("button", name="Save", exact=True).click()

    message = manager_page.get_by_text("SEO data has been saved.")
    expect(message).to_be_visible()
    message.evaluate("el => el.setAttribute('data-message', '')")
    assert _overlap(manager_page, "[data-message]", "body > nav.navbar") == 0
