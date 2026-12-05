"""A shop manager finds a discount by typing into the search field of the sidebar and saves its criteria."""

import re

from playwright.sync_api import Page, expect

from lfs.criteria.models import CartPriceCriterion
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


def test_saving_the_criteria_shows_the_message_and_it_fades_out(manager_page: Page, shop) -> None:
    summer = Discount.objects.create(name="Summer sale", value=10.0)
    CartPriceCriterion.objects.create(content=summer, operator=CartPriceCriterion.GREATER_THAN, value=50)
    manager_page.goto(f"/manage/discount/{summer.id}/criteria")
    manager_page.locator("tbody.criteria tr.criterion").first.locator(".criterion-delete-button").click()

    manager_page.locator(".lfs-action-bar").get_by_role("button", name="Save", exact=True).click()

    message = manager_page.get_by_text("Criteria have been saved.")
    expect(message).to_be_visible()
    expect(message).to_be_hidden()
