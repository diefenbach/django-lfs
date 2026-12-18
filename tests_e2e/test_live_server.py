"""The live server of the end-to-end tests (conftest.py) answers requests that a page sends at the same time without
errors, as a shop's server does."""

from playwright.sync_api import Page

from lfs.catalog.models import Product
from lfs.tax.models import Tax


def test_requests_sent_at_the_same_time_are_all_answered(visitor_page: Page, tax: Tax) -> None:
    """All threads of the live server share the one connection to the in-memory database. Answering two requests at
    once on it failed now and then ("bad parameter or other API misuse"), and the page got a server error: a test
    whose page sent two requests close together (a held request let go, a page loading two things) failed at random.
    """
    for number in range(10):
        Product.objects.create(name=f"Plant {number}", slug=f"plant-{number}", price=5, tax=tax, active=True)
    visitor_page.goto("/")

    for _ in range(3):
        statuses = visitor_page.evaluate(
            """() => Promise.all([...Array(30).keys()].map(
                (number) => fetch(`/product/plant-${number % 10}/`).then((response) => response.status)))"""
        )
        assert set(statuses) == {200}
