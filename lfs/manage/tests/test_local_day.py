"""Date filters and counts of the management use the shop's day, not the UTC day. At 0:30 on 1 December in Berlin it
is still 30 November in UTC: "today" must mean 1 December, "this month" December and "this year" must not count the
orders of the previous month."""

import datetime

import pytest
from django.urls import reverse
from django.utils import timezone

from lfs.addresses.models import Address
from lfs.order.models import Order

pytestmark = pytest.mark.django_db

# 0:30 on 1 December 2026 in Berlin.
NOW = datetime.datetime(2026, 11, 30, 23, 30, tzinfo=datetime.timezone.utc)


@pytest.fixture(autouse=True)
def berlin_just_after_midnight(monkeypatch, settings):
    """Run the tests at 0:30 on 1 December in Berlin."""
    settings.TIME_ZONE = "Europe/Berlin"
    monkeypatch.setattr(timezone, "now", lambda: NOW)


EXPECTED_START = [("today", "2026-12-01"), ("week", "2026-11-25"), ("month", "2026-12-01")]


@pytest.mark.parametrize("filter_type,start", EXPECTED_START)
def test_predefined_order_filter_starts_on_the_shops_day(manager, filter_type: str, start: str):
    manager.get(reverse("lfs_manage_apply_predefined_order_filter", kwargs={"filter_type": filter_type}))

    assert manager.session["order-filters"]["start"] == start


@pytest.mark.parametrize("filter_type,start", EXPECTED_START)
def test_predefined_customer_filter_starts_on_the_shops_day(manager, filter_type: str, start: str):
    manager.get(reverse("lfs_apply_predefined_customer_filter_list", kwargs={"filter_type": filter_type}))

    assert manager.session["customer-filters"]["start"] == start


def test_dashboard_counts_the_revenue_of_the_shops_day_month_and_year(manager):
    address = Address.objects.create()

    def order(at: datetime.datetime, price: float) -> None:
        o = Order.objects.create(invoice_address=address, shipping_address=address, price=price)
        Order.objects.filter(pk=o.pk).update(created=at)

    order(timezone.make_aware(datetime.datetime(2026, 12, 1, 0, 10)), 1)  # today
    order(timezone.make_aware(datetime.datetime(2026, 11, 30, 12, 0)), 10)  # last month, this year
    order(timezone.make_aware(datetime.datetime(2025, 12, 31, 23, 50)), 100)  # last year

    sections = manager.get(reverse("lfs_manage_dashboard")).context["sections"]
    revenue = {item["tile"].key: item["data"] for section in sections for item in section["tiles"]}

    assert [revenue[f"revenue-{period}"]["period"]["revenue"] for period in ("today", "month", "year")] == [1, 1, 11]
