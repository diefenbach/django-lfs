"""The review form of django-reviews takes a content type and an object id from the URL. An attacker puts in the id of
another customer's order or account instead of a product's to read that customer's data or attach a review to it, or
the id of an inactive (unpublished) product to read it before it is published. Product ids are sequential, so they can
be enumerated."""

import pytest
import reviews.utils
from django.contrib.auth.models import User
from django.contrib.contenttypes.models import ContentType
from django.test import Client
from django.urls import reverse
from reviews.models import Review

from lfs.catalog.models import Product
from lfs.catalog.settings import VARIANT
from lfs.order.models import Order

pytestmark = pytest.mark.django_db


def review_url(model: type, pk: int) -> str:
    """The URL of the review form for the object ``pk`` of ``model``."""
    return reverse("reviews_add", args=[ContentType.objects.get_for_model(model).pk, pk])


def test_visitor_cannot_read_another_customers_order_through_the_review_form(victim, client):
    response = client.get(review_url(Order, victim.order.pk))

    html = response.content.decode()
    assert "Victim" not in html
    assert "Spade" not in html


def test_visitor_cannot_read_another_customers_email_through_the_review_form(victim, client):
    response = client.get(review_url(User, victim.user.pk))

    assert "victim@example.com" not in response.content.decode()


@pytest.mark.parametrize("form", ["add", "re-edit"])
def test_visitor_cannot_attach_a_review_to_another_customers_order(victim, form):
    client = Client(raise_request_exception=False)
    order_type = ContentType.objects.get_for_model(Order)
    url = review_url(Order, victim.order.pk) if form == "add" else reverse("reviews_reedit")

    response = client.post(
        url,
        {"content_type_id": order_type.pk, "content_id": victim.order.pk, "score": "5.0", "comment": "hacked"},
    )

    assert not Review.objects.filter(content_type=order_type).exists()
    assert response.status_code in (302, 403, 404)


def test_review_form_still_works_for_a_product(victim, client, product):
    """The counterpart of the attacks above: reviewing a product, as the form is meant for, works."""
    response = client.post(
        review_url(type(product), product.pk),
        {"content_type_id": ContentType.objects.get_for_model(product).pk, "content_id": product.pk, "score": "5.0"},
    )

    assert response.status_code == 302
    assert Review.objects.filter(content_id=product.pk, score=5.0).exists()


needs_reviewable_hook = pytest.mark.skipif(
    not hasattr(reviews.utils, "is_reviewable"),
    reason="needs django-reviews with the setting REVIEWS_IS_REVIEWABLE (3.1)",
)


@pytest.fixture
def inactive_product(shop) -> Product:
    """An unpublished product whose product page is a 404."""
    return Product.objects.create(name="Secret Spade", slug="secret-spade", active=False)


@pytest.fixture
def variant_of_inactive_parent(inactive_product) -> Product:
    """An active variant of the unpublished product; it counts as inactive, too."""
    return Product.objects.create(
        name="Secret Spade XL", slug="secret-spade-xl", sub_type=VARIANT, parent=inactive_product, active=True
    )


@needs_reviewable_hook
@pytest.mark.parametrize("fixture", ["inactive_product", "variant_of_inactive_parent"])
def test_visitor_cannot_read_an_inactive_product_through_the_review_form(client, request, fixture):
    product = request.getfixturevalue(fixture)

    response = client.get(review_url(Product, product.pk))

    assert response.status_code == 404
    assert "Secret Spade" not in response.content.decode()


@needs_reviewable_hook
@pytest.mark.parametrize("form", ["add", "re-edit", "preview"])
def test_visitor_cannot_review_an_inactive_product(client, inactive_product, form):
    url = {
        "add": review_url(Product, inactive_product.pk),
        "re-edit": reverse("reviews_reedit"),
        "preview": reverse("reviews_preview"),
    }[form]
    data = {
        "content_type_id": ContentType.objects.get_for_model(Product).pk,
        "content_id": inactive_product.pk,
        "score": "5.0",
    }

    response = client.post(url, data)

    assert response.status_code == 404
    assert "Secret Spade" not in response.content.decode()
    assert not Review.objects.exists()
