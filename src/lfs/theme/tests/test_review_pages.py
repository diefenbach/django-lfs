"""Pages around writing a review: the form, the thank-you page after sending it, and the note for who has rated."""

import re

import pytest
from django.contrib.contenttypes.models import ContentType
from django.core.management import call_command
from django.test import Client
from django.urls import reverse
from reviews.models import Review

from lfs.catalog.models import Product


@pytest.fixture
def spade(db):
    call_command("loaddata", "lfs_shop.xml", verbosity=0)
    return Product.objects.create(name="Spade", slug="spade", active=True, price=10)


def add_url(product: Product) -> str:
    return reverse("reviews_add", args=[ContentType.objects.get_for_model(Product).id, product.id])


def send_review(client, product: Product):
    """Send the review form for ``product`` and follow to the page it leads to."""
    content_type = ContentType.objects.get_for_model(Product)
    form = {"score": "5.0", "comment": "Good", "content_type_id": content_type.id, "content_id": product.id}
    return client.post(add_url(product), form, follow=True)


def buttons(html: str) -> list[tuple[str, str]]:
    """Return text and target of each button link in the page content."""
    content = html[html.index('<div class="review-card') :]
    return re.findall(r'<a class="btn[^"]*" href="([^"]*)">([^<]*)</a>', content)


def test_the_review_form_fills_the_row_beside_the_product(client, spade):
    """Product (3 of 12 columns) and form (6) left a quarter of the row empty on the right."""
    html = client.get(add_url(spade)).content.decode()

    row = html[html.index('class="row g-4 review-form"') :]
    product, form = re.findall(r'<div class="(col-[^"]*)">', row)[:2]
    widths = [int(re.search(r"col-lg-(\d+)", columns)[1]) for columns in (product, form)]
    assert sum(widths) == 12


def test_after_sending_a_review_buttons_lead_back_to_the_product_or_on_to_the_shop(client, spade):
    """It was a bare list of two text links below "Thank you"."""
    html = send_review(client, spade).content.decode()

    assert "Thank you for your review!" in html
    assert buttons(html) == [
        (spade.get_absolute_url(), "Back to the product"),
        (reverse("lfs_shop_view"), "Continue shopping"),
    ]


def test_the_thank_you_page_without_a_reviewed_product_only_leads_to_the_shop(client, db):
    call_command("loaddata", "lfs_shop.xml", verbosity=0)

    html = client.get(reverse("reviews_thank_you")).content.decode()

    assert buttons(html) == [(reverse("lfs_shop_view"), "Continue shopping")]


def test_who_has_rated_is_told_so_and_can_go_back_or_on_to_the_shop(client, spade):
    send_review(client, spade)

    html = client.get(add_url(spade), follow=True).content.decode()

    assert "You have already rated this product." in html
    assert buttons(html) == [
        ("javascript:history.back()", "Back to the product"),
        (reverse("lfs_shop_view"), "Continue shopping"),
    ]


def form_fields(html: str) -> dict[str, str]:
    """Return the name and value of each hidden field in the page, as the browser sends them with the form."""
    return dict(re.findall(r'<input type="hidden"\s+name="([^"]*)"\s+value="([^"]*)"', html))


def test_a_review_is_saved_after_its_preview(spade, settings):
    """The preview's form had no CSRF token, so its Submit button was always refused (403)."""
    settings.REVIEWS_SHOW_PREVIEW = True
    browser = Client(enforce_csrf_checks=True)
    content_type = ContentType.objects.get_for_model(Product)
    form = form_fields(browser.get(add_url(spade)).content.decode())
    review = {"score": "5.0", "comment": "Good", "content_type_id": content_type.id, "content_id": spade.id}
    preview = browser.post(add_url(spade), form | review).content.decode()
    assert "Preview" in preview

    response = browser.post(reverse("reviews_reedit"), form_fields(preview) | {"save": "1"})

    assert response["Location"] == reverse("reviews_thank_you")
    assert [(r.score, r.comment) for r in Review.objects.all()] == [(5.0, "Good")]


NOINDEX = '<meta name="robots" content="noindex">'


def test_the_review_form_is_not_indexed(client, spade):
    """Search engines indexed the bare form URLs linked from every product page, because nothing on them said noindex."""
    html = client.get(add_url(spade)).content.decode()

    assert NOINDEX in html[: html.index("</head>")]


def test_the_review_preview_is_not_indexed(client, spade, settings):
    settings.REVIEWS_SHOW_PREVIEW = True
    content_type = ContentType.objects.get_for_model(Product)
    review = {"score": "4.0", "comment": "Good", "content_type_id": content_type.id, "content_id": spade.id}

    html = client.post(add_url(spade), review).content.decode()

    assert reverse("reviews_reedit") in html
    assert NOINDEX in html[: html.index("</head>")]
