"""The review form of django-reviews takes a content type and an object id from the URL. An attacker puts in the id of
another customer's order or account instead of a product's to read that customer's data or attach a review to it."""

import pytest
from django.contrib.auth.models import User
from django.contrib.contenttypes.models import ContentType
from django.test import Client
from django.urls import reverse
from reviews.models import Review

from lfs.order.models import Order

pytestmark = pytest.mark.django_db

BUG = "the review form loads any object by content type and id and shows its name, see todo 2026-12-05 attack tests"


def review_url(model: type, pk: int) -> str:
    """The URL of the review form for the object ``pk`` of ``model``."""
    return reverse("reviews_add", args=[ContentType.objects.get_for_model(model).pk, pk])


@pytest.mark.xfail(strict=True, reason=f"Customer name and date of an order leak: {BUG}")
def test_visitor_cannot_read_another_customers_order_through_the_review_form(victim, client):
    response = client.get(review_url(Order, victim.order.pk))

    html = response.content.decode()
    assert "Victim" not in html
    assert "Spade" not in html


@pytest.mark.xfail(strict=True, reason=f"The e-mail address of any account leaks: {BUG}")
def test_visitor_cannot_read_another_customers_email_through_the_review_form(victim, client):
    response = client.get(review_url(User, victim.user.pk))

    assert "victim@example.com" not in response.content.decode()


@pytest.mark.xfail(
    strict=True,
    reason="A review is stored for an order (any object), then the cache listener fails with a 500, "
    "see todo 2026-12-05 attack tests",
)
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
