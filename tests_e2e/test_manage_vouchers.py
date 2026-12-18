"""A shop manager finds a voucher group by typing into the search field of the sidebar, and deletes selected
vouchers after confirming in a modal."""

import re

import pytest

from playwright.sync_api import Dialog, Locator, Page, expect

from lfs.voucher.models import Voucher, VoucherGroup
from lfs.voucher.settings import ABSOLUTE


def test_manager_searches_voucher_groups_in_sidebar(manager_page: Page, shop) -> None:
    newsletter = VoucherGroup.objects.create(name="Newsletter")
    VoucherGroup.objects.create(name="Trade fair")
    manager_page.goto(f"/manage/voucher-group/{newsletter.id}/data")
    sidebar = manager_page.get_by_role("complementary")
    expect(sidebar.get_by_role("link", name="Trade fair")).to_be_visible()

    sidebar.get_by_role("searchbox", name="Search voucher groups").fill("News")

    expect(sidebar.get_by_role("link", name="Trade fair")).to_be_hidden()
    expect(sidebar.get_by_role("link", name="Newsletter")).to_be_visible()
    expect(manager_page).to_have_url(re.compile(r"\?q=News$"))


def open_delete_modal(page: Page, group: VoucherGroup, *numbers: str) -> tuple[Locator, list[Dialog]]:
    """Selects the vouchers ``numbers`` on the vouchers tab of ``group`` and clicks "Delete selected vouchers";
    returns the confirmation modal and the native dialogs that opened."""
    dialogs: list[Dialog] = []
    page.on("dialog", lambda dialog: (dialogs.append(dialog), dialog.dismiss()))
    page.goto(f"/manage/voucher-group/{group.id}/vouchers")
    for number in numbers:
        page.get_by_role("row").filter(has_text=number).get_by_role("checkbox").check()
    page.get_by_role("button", name="Delete selected vouchers").click()
    modal = page.locator("#lfs-modal-lg")
    expect(modal.get_by_role("heading", name="Delete selected vouchers")).to_be_visible()
    return modal, dialogs


@pytest.fixture
def newsletter(shop) -> VoucherGroup:
    """A voucher group with the unused vouchers NEW1 and NEW2 and the used voucher USED1."""
    group = VoucherGroup.objects.create(name="Newsletter")
    for number, used in [("NEW1", 0), ("NEW2", 0), ("USED1", 1)]:
        Voucher.objects.create(group=group, number=number, kind_of=ABSOLUTE, value=5.0, used_amount=used)
    return group


def numbers(group: VoucherGroup) -> list[str]:
    """The numbers of the group's vouchers, sorted."""
    return sorted(group.vouchers.values_list("number", flat=True))


def test_manager_deletes_selected_vouchers_after_confirming(manager_page: Page, newsletter: VoucherGroup) -> None:
    modal, dialogs = open_delete_modal(manager_page, newsletter, "NEW1", "USED1")
    expect(modal.get_by_text("2 vouchers will be deleted.")).to_be_visible()
    expect(modal.get_by_text("1 of them has already been used.")).to_be_visible()
    assert numbers(newsletter) == ["NEW1", "NEW2", "USED1"]

    modal.get_by_role("button", name="Delete selected vouchers").click()

    expect(manager_page.get_by_text("2 vouchers have been deleted.")).to_be_visible()
    assert numbers(newsletter) == ["NEW2"]
    assert dialogs == []


def test_cancel_deletes_no_voucher(manager_page: Page, newsletter: VoucherGroup) -> None:
    modal, dialogs = open_delete_modal(manager_page, newsletter, "NEW1")

    modal.get_by_role("button", name="Cancel").click()

    expect(modal).to_be_hidden()
    assert numbers(newsletter) == ["NEW1", "NEW2", "USED1"]
    assert dialogs == []


def test_without_selection_the_modal_asks_to_select_vouchers(manager_page: Page, newsletter: VoucherGroup) -> None:
    modal, dialogs = open_delete_modal(manager_page, newsletter)

    expect(modal.get_by_text("Please select the vouchers you want to delete first.")).to_be_visible()
    expect(modal.get_by_role("button", name="Delete")).to_have_count(0)
    assert dialogs == []


def test_select_all_selects_the_vouchers_a_search_found(manager_page: Page, newsletter: VoucherGroup) -> None:
    """The search swaps the table; the "select all" checkbox of the new table selects its vouchers."""
    manager_page.goto(f"/manage/voucher-group/{newsletter.id}/vouchers")
    manager_page.get_by_role("searchbox", name="Search vouchers").fill("NEW")
    expect(manager_page.get_by_role("row").filter(has_text="USED1")).to_have_count(0)

    manager_page.get_by_role("row").first.get_by_role("checkbox").check()
    manager_page.get_by_role("button", name="Delete selected vouchers").click()

    expect(manager_page.locator("#lfs-modal-lg").get_by_text("2 vouchers will be deleted.")).to_be_visible()
