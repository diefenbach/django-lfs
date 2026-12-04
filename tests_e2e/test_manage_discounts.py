"""A shop manager finds a discount by typing into the search field of the sidebar."""

import re

from playwright.sync_api import Page, expect

from lfs.discounts.models import Discount


def test_manager_searches_discounts_in_sidebar(manager_page: Page, shop) -> None:
    summer = Discount.objects.create(name="Summer sale", value=10.0)
    Discount.objects.create(name="Winter sale", value=5.0)
    manager_page.goto(f"/manage/discount/{summer.id}/data")
    sidebar = manager_page.get_by_role("complementary")
    expect(sidebar.get_by_role("link", name="Winter sale")).to_be_visible()

    sidebar.get_by_role("searchbox", name="Search discounts").fill("Summer")

    expect(sidebar.get_by_role("link", name="Winter sale")).to_be_hidden()
    expect(sidebar.get_by_role("link", name="Summer sale")).to_be_visible()
    expect(manager_page).to_have_url(re.compile(r"\?q=Summer$"))
