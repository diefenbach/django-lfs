"""A shop manager adds a shipping method through the modal on the page of an existing one."""

from decimal import Decimal

import re

import pytest
from playwright.sync_api import Page, expect

from lfs.criteria.models import CartPriceCriterion
from lfs.shipping.models import ShippingMethod


@pytest.fixture
def standard_with_criterion(standard_shipping: ShippingMethod) -> ShippingMethod:
    """The standard shipping method, valid only for carts above 50."""
    CartPriceCriterion.objects.create(content=standard_shipping, operator=CartPriceCriterion.GREATER_THAN, value=50)
    return standard_shipping


def add_shipping_method(page: Page, name: str) -> None:
    """Adds a shipping method with the given name through the modal and waits for the browser to open it."""
    page.get_by_role("button", name="Add Shipping Method").click()
    dialog = page.get_by_role("dialog")
    # Not by its label: the modal's field has the same id as the page's name field, so its label points there.
    dialog.get_by_role("textbox").fill(name)
    dialog.get_by_role("button", name="Add Shipping Method").click()
    # Wait for the browser to arrive before looking into the database: the click returns before the server has saved.
    expect(page.get_by_role("navigation", name="Breadcrumb")).to_contain_text(name)


def test_adding_from_data_tab_creates_a_method_and_leaves_the_open_one_alone(
    manager_page: Page, standard_shipping: ShippingMethod
) -> None:
    manager_page.goto(f"/manage/shipping-method/{standard_shipping.id}/data")
    add_shipping_method(manager_page, "Express")

    express = ShippingMethod.objects.get(name="Express")
    expect(manager_page).to_have_url(re.compile(rf"/manage/shipping-method/{express.id}/data$"))
    standard_shipping.refresh_from_db()
    assert standard_shipping.name == "Standard"
    assert standard_shipping.active is True
    assert standard_shipping.price == Decimal("4.90")


def test_adding_from_criteria_tab_keeps_the_criteria_of_the_open_method(
    manager_page: Page, standard_with_criterion: ShippingMethod
) -> None:
    manager_page.goto(f"/manage/shipping-method/{standard_with_criterion.id}/criteria/")
    add_shipping_method(manager_page, "Express")

    assert ShippingMethod.objects.filter(name="Express").exists()
    assert list(CartPriceCriterion.objects.values_list("content_id", "value")) == [(standard_with_criterion.id, 50)]
