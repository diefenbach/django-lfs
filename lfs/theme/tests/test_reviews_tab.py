"""Reviews tab of the product page: average and number of reviews, one card per review, and a button to write one."""

from html.parser import HTMLParser

import pytest
from django.contrib.auth.models import User
from django.contrib.contenttypes.models import ContentType
from django.core.management import call_command
from django.urls import reverse

from lfs.catalog.models import Product
from reviews.models import Review


class Reviews(HTMLParser):
    """Collects the text of the reviews tab's summary, its cards, its empty note and its write button."""

    CLASSES = ("review-summary", "review", "reviews-empty", "review-button", "review-done")

    def __init__(self) -> None:
        super().__init__()
        self.open: list[tuple[str, int]] = []
        self.found: dict[str, list[str]] = {name: [] for name in self.CLASSES}
        self.links: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = dict(attrs)
        classes = (attributes.get("class") or "").split()
        if tag == "a" and "review-button" in classes:
            self.links.append(attributes.get("href") or "")
        self.open = [(name, depth + 1) for name, depth in self.open]
        for name in self.CLASSES:
            if name in classes:
                self.found[name].append("")
                self.open.append((name, 1))

    def handle_endtag(self, tag: str) -> None:
        self.open = [(name, depth - 1) for name, depth in self.open if depth > 1]

    def handle_data(self, data: str) -> None:
        for name, _depth in self.open:
            self.found[name][-1] += " " + data

    def texts(self, name: str) -> list[str]:
        """Return the text of each element with the class ``name``, whitespace collapsed."""
        return [" ".join(text.split()) for text in self.found[name]]


@pytest.fixture
def spade(db):
    call_command("loaddata", "lfs_shop.xml", verbosity=0)
    return Product.objects.create(name="Spade", slug="spade", active=True, price=10)


def review(product: Product, score: float, name: str, **fields) -> Review:
    """Add an active review of ``product``."""
    return Review.objects.create(
        content_type=ContentType.objects.get_for_model(Product),
        content_id=product.id,
        score=score,
        user_name=name,
        comment=f"Comment by {name}",
        active=True,
        **fields,
    )


def reviews_tab(client) -> Reviews:
    parser = Reviews()
    parser.feed(client.get(reverse("lfs_product", kwargs={"slug": "spade"})).content.decode())
    return parser


def test_the_tab_shows_the_average_and_the_number_of_reviews(client, spade):
    for score, name in ((5, "Ann"), (5, "Bob"), (4, "Cid")):
        review(spade, score, name)

    tab = reviews_tab(client)

    assert tab.texts("review-summary") == ["4.7 of 5 · 3 reviews"]  # tests run in English


def test_each_review_is_a_card_with_name_and_comment(client, spade):
    review(spade, 5, "Ann")
    review(spade, 3, "Bob")

    cards = reviews_tab(client).texts("review")

    assert len(cards) == 2
    assert all(any(f"{name} " in card and f"Comment by {name}" in card for card in cards) for name in ("Ann", "Bob"))


def test_a_product_without_reviews_invites_to_write_the_first(client, spade):
    tab = reviews_tab(client)

    assert tab.texts("review-summary") == []
    assert tab.texts("reviews-empty") == ["There are no ratings for this product. Be the first one! Write a review"]


def test_writing_a_review_is_a_button_to_the_review_form(client, spade):
    """It was a plain text link below the reviews, easy to miss."""
    content_type = ContentType.objects.get_for_model(Product)
    review(spade, 5, "Ann")

    tab = reviews_tab(client)

    assert tab.links == [reverse("reviews_add", args=[content_type.id, spade.id])]
    assert tab.texts("review-button") == ["Write a review"]


def test_who_has_rated_gets_a_note_instead_of_the_button(client, spade):
    user = User.objects.create_user("ann", password="secret")
    review(spade, 5, "Ann", user=user)
    client.force_login(user)

    tab = reviews_tab(client)

    assert tab.links == []
    assert tab.texts("review-done") == ["You have already rated this product."]
