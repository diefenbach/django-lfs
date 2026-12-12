"""Reviews of a product with variants belong to the parent, which rating mails link to: the product page of any
variant shows the parent's reviews and average and lets visitors review the parent, and the average rating portlet
and ``Product.get_average_rating`` use the parent."""

import pytest
from django.contrib.contenttypes.models import ContentType
from django.template import Context
from django.urls import reverse
from reviews.models import Review

from lfs.catalog.models import Product
from lfs.catalog.settings import PRODUCT_WITH_VARIANTS, VARIANT
from lfs.portlet.models import AverageRatingPortlet

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("shop")]


@pytest.fixture
def shirt() -> Product:
    """An active product with variants with one active variant, "Shirt S"."""
    shirt = Product.objects.create(name="Shirt", slug="shirt", price=10, sub_type=PRODUCT_WITH_VARIANTS, active=True)
    Product.objects.create(name="Shirt S", slug="shirt-s", parent=shirt, sub_type=VARIANT, active=True)
    return shirt


def review(product: Product, score: float, comment: str = "") -> Review:
    """Store an active review of the product."""
    return Review.objects.create(
        content_type=ContentType.objects.get_for_model(Product),
        content_id=product.id,
        score=score,
        comment=comment,
        active=True,
    )


def test_the_variant_page_shows_the_reviews_of_the_parent(client, shirt):
    review(shirt, 4, "Fits well")

    response = client.get(reverse("lfs_product", args=["shirt-s"]))

    content = response.content.decode()
    assert "Fits well" in content
    assert "<strong>4.0</strong> of 5 · 1 review" in content
    assert '<span class="average-rating-amount">(1)</span>' in content


def test_the_variant_page_lets_visitors_review_the_parent(client, shirt):
    ctype = ContentType.objects.get_for_model(Product)
    variant = Product.objects.get(slug="shirt-s")

    content = client.get(reverse("lfs_product", args=["shirt-s"])).content.decode()

    assert reverse("reviews_add", args=[ctype.id, shirt.id]) in content
    assert reverse("reviews_add", args=[ctype.id, variant.id]) not in content


def test_the_average_rating_of_a_variant_is_the_parents(shirt):
    review(shirt, 2)
    review(shirt, 4)

    assert Product.objects.get(slug="shirt-s").get_average_rating() == (3.0, 2)


def test_the_average_rating_portlet_of_a_variant_shows_the_parents_rating(shirt, request_):
    review(shirt, 5)
    portlet = AverageRatingPortlet(title="Rating")

    html = portlet.render(Context({"product": Product.objects.get(slug="shirt-s"), "request": request_}))

    assert "Score: 5.00, based on" in html
    assert "1 review." in html
