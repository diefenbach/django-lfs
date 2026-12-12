"""The review preview (django-reviews with REVIEWS_SHOW_PREVIEW): its form must be accepted by the CSRF check."""

import re

from django.contrib.contenttypes.models import ContentType
from django.core.management import call_command
from django.test import Client
from django.urls import reverse

from lfs.catalog.models import Product
from reviews.models import Review


def test_review_sent_from_the_preview_is_saved(db, settings):
    settings.REVIEWS_SHOW_PREVIEW = True
    call_command("loaddata", "lfs_shop.xml", verbosity=0)
    product = Product.objects.create(name="Gartentor", slug="gartentor", price=10, active=True)
    client = Client(enforce_csrf_checks=True)
    url = reverse("reviews_add", args=(ContentType.objects.get_for_model(Product).id, product.id))
    [token] = re.findall(r'name="csrfmiddlewaretoken" value="([^"]+)"', client.get(url).content.decode())[:1]
    fields = {
        "content_type_id": ContentType.objects.get_for_model(Product).id,
        "content_id": product.id,
        "score": "4.0",
        "comment": "Gut",
        "user_name": "Erika",
        "user_email": "",
    }
    preview = client.post(url, {**fields, "csrfmiddlewaretoken": token}).content.decode()

    [form] = re.findall(r'<form action="[^"]*re-edit/"\s+method="post">(.*?)</form>', preview, re.S)
    data = dict(re.findall(r'<input type="hidden"\s+name="([^"]+)"\s+value="([^"]*)"', form))
    client.post(reverse("reviews_reedit"), {**data, "save": "Submit"})

    assert Review.objects.filter(content_id=product.id, score=4).exists()
