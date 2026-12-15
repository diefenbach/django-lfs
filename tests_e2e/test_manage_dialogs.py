"""A shop manager works the management's dialogs with the keyboard alone: Tab reaches Cancel before the primary button,
as they stand on screen, and Enter on the primary button does what it says."""

from playwright.sync_api import Locator, Page, expect

from lfs.shipping.models import ShippingMethod


def tab_to(page: Page, button: Locator, limit: int = 10) -> list[str]:
    """Press Tab until ``button`` has the focus and return the names of the buttons focused on the way."""
    passed = []
    for _ in range(limit):
        if button.evaluate("element => element === document.activeElement"):
            return passed
        page.keyboard.press("Tab")
        passed.append(page.evaluate("document.activeElement.textContent.trim()"))
    raise AssertionError(f"Tab did not reach the button; it passed {passed}")


def test_manager_adds_a_shipping_method_with_the_keyboard(
    manager_page: Page, standard_shipping: ShippingMethod
) -> None:
    manager_page.goto(f"/manage/shipping-method/{standard_shipping.id}/data")

    manager_page.get_by_role("button", name="Add shipping method").focus()
    manager_page.keyboard.press("Enter")
    dialog = manager_page.get_by_role("dialog")
    dialog.get_by_role("textbox").focus()
    manager_page.keyboard.type("Express")
    passed = tab_to(manager_page, dialog.get_by_role("button", name="Add shipping method"))
    manager_page.keyboard.press("Enter")

    expect(manager_page.get_by_role("navigation", name="Breadcrumb")).to_contain_text("Express")
    assert passed[-2:] == ["Cancel", "Add shipping method"]
    assert ShippingMethod.objects.filter(name="Express").exists()


def test_manager_deletes_a_shipping_method_with_the_keyboard(
    manager_page: Page, standard_shipping: ShippingMethod
) -> None:
    express = ShippingMethod.objects.create(name="Express", price=9.9)
    manager_page.goto(f"/manage/shipping-method/{express.id}/data")

    manager_page.get_by_role("button", name="Delete shipping method").focus()
    manager_page.keyboard.press("Enter")
    dialog = manager_page.get_by_role("dialog")
    expect(dialog.get_by_role("heading", name="Delete shipping method")).to_be_visible()
    passed = tab_to(manager_page, dialog.get_by_role("button", name="Delete shipping method"))
    manager_page.keyboard.press("Enter")

    expect(manager_page.get_by_role("navigation", name="Breadcrumb")).not_to_contain_text("Express")
    assert passed[-2:] == ["Cancel", "Delete shipping method"]
    assert not ShippingMethod.objects.filter(pk=express.pk).exists()
