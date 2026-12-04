"""A shop manager finds a voucher group by typing into the search field of the sidebar."""

import re

from playwright.sync_api import Page, expect

from lfs.voucher.models import VoucherGroup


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
