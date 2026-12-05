"""The date picker of the management writes dates in the format of the active language, the format in which Django
renders and reads them, so a date chosen in the picker filters the list in every language."""

import datetime

import pytest
from playwright.sync_api import Page, expect

from lfs.customer.models import Customer


@pytest.mark.parametrize("language, date_format", [("en", "%Y-%m-%d"), ("de", "%d.%m.%Y")])
def test_a_date_chosen_in_the_picker_filters_the_customers(
    manager_page: Page, customer: Customer, settings, language: str, date_format: str
) -> None:
    settings.LANGUAGE_CODE = language
    manager_page.goto("/manage/customers/")

    start = manager_page.locator("#id_start")
    start.click()
    manager_page.locator(".flatpickr-calendar.open .flatpickr-day.today").click()
    today = datetime.date.today().strftime(date_format)
    expect(start).to_have_value(today)
    manager_page.locator("form:has(#id_start)").locator("button[type=submit]").click()

    # The page comes back with the stored filter, which it shows only when the server took the date.
    expect(manager_page.locator("#id_start")).to_have_value(today)
    expect(manager_page.get_by_text("jane@example.com").first).to_be_visible()
