"""The reviews on a product page: they show the reviewer's name, never the e-mail address given with the review."""

from django.contrib.contenttypes.models import ContentType
from django.core.management import call_command
from django.test import Client

from lfs.catalog.models import Product
from reviews.models import Review


def test_product_page_shows_reviewer_name_but_not_email(db):
    call_command("loaddata", "lfs_shop.xml", verbosity=0)
    product = Product.objects.create(name="Gartentor", slug="gartentor", price=10, active=True)
    Review.objects.create(
        content_type=ContentType.objects.get_for_model(Product),
        content_id=product.id,
        user_name="Erika",
        user_email="erika@example.com",
        score=4.0,
        comment="Gut",
        active=True,
    )

    page = Client().get(product.get_absolute_url()).content.decode()

    assert "Erika" in page
    assert "erika@example.com" not in page
