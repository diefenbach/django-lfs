"""Product cards show stars and the number of reviews, only for products with active reviews: in categories, on the
start page and in search results."""

import re

import pytest
from django.contrib.contenttypes.models import ContentType
from django.core.management import call_command
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import translation

from lfs.catalog.models import Category, Product
from lfs.marketing.models import Topseller
from reviews.models import Review


@pytest.fixture
def boards(db):
    """A category with a reviewed board (scores 5 and 4, one inactive 1) and a board without reviews."""
    call_command("loaddata", "lfs_shop.xml", verbosity=0)
    category = Category.objects.create(name="Dielen", slug="dielen")
    reviewed = Product.objects.create(name="Lärchendiele", slug="laerche", active=True, price=10)
    plain = Product.objects.create(name="Kieferndiele", slug="kiefer", active=True, price=10)
    category.products.add(reviewed, plain)
    content_type = ContentType.objects.get_for_model(Product)
    for score, active in ((5, True), (4, True), (1, False)):
        Review.objects.create(
            content_type=content_type, content_id=reviewed.id, user_name="Kunde", score=score, active=active
        )
    return reviewed


def get(client, url: str) -> str:
    with translation.override("de"):
        response = client.get(url)
    assert response.status_code == 200
    return response.content.decode()


def rating(html: str, slug: str) -> tuple[str, str] | None:
    """(aria-label of the stars, review count) of the card of ``slug``, read where the card shows them: in its header
    band, right after the name. None when the card shows no rating there."""
    start = html.rindex('<div class="product row', 0, html.index(f'/product/{slug}/"'))
    end = html.find('<div class="product row', start + 1)
    card = html[start : end if end != -1 else len(html)]
    match = re.search(
        r'<div class="product-header">\s*<h[23] class="product-title">.*?</h[23]>\s*'
        r'<div class="card-rating">.*?aria-label="([^"]+)".*?card-rating-amount">\((\d+)\)',
        card,
        re.S,
    )
    return match.groups() if match else None


def test_category_card_shows_the_average_of_the_active_reviews_and_their_number(client, boards):
    html = get(client, reverse("lfs_category", kwargs={"slug": "dielen"}))

    assert rating(html, "laerche") == ("4,5 von 5 Sternen", "2")


def test_card_of_a_product_without_reviews_shows_no_rating(client, boards):
    html = get(client, reverse("lfs_category", kwargs={"slug": "dielen"}))

    assert rating(html, "kiefer") is None


def test_search_result_card_shows_the_rating(client, boards):
    html = get(client, reverse("lfs_search") + "?q=diele")

    assert rating(html, "laerche") == ("4,5 von 5 Sternen", "2")


def test_topseller_card_on_the_start_page_shows_the_rating(client, boards):
    Topseller.objects.create(product=boards, position=1)

    html = get(client, reverse("lfs_shop_view"))

    assert rating(html, "laerche") == ("4,5 von 5 Sternen", "2")


def test_ratings_of_a_list_need_one_query_however_many_cards(client, boards):
    """One query per card would slow down every category page with the number of its products."""
    category = Category.objects.get(slug="dielen")
    url = reverse("lfs_category", kwargs={"slug": "dielen"})

    def review_queries() -> int:
        with CaptureQueriesContext(connection) as queries:
            get(client, url)
        return sum('"reviews_review"' in query["sql"] for query in queries.captured_queries)

    few = review_queries()
    for number in range(5):
        category.products.add(
            Product.objects.create(name=f"Diele {number}", slug=f"diele-{number}", active=True, price=10)
        )

    assert review_queries() == few == 1
