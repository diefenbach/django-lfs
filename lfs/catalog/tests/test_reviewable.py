"""``lfs.catalog.utils.is_reviewable`` is django-reviews' hook REVIEWS_IS_REVIEWABLE: visitors may review only
products they can see in the shop."""

import pytest
from django.test import RequestFactory

from lfs.catalog.models import Product
from lfs.catalog.settings import VARIANT
from lfs.catalog.utils import is_reviewable
from lfs.page.models import Page

pytestmark = pytest.mark.usefixtures("shop")


@pytest.fixture
def request_():
    """A visitor's request."""
    return RequestFactory().get("/")


def test_an_active_product_is_reviewable(request_):
    assert is_reviewable(request_, Product.objects.create(slug="active", active=True))


def test_an_inactive_product_is_not_reviewable(request_):
    assert not is_reviewable(request_, Product.objects.create(slug="inactive", active=False))


def test_an_active_variant_of_an_inactive_parent_is_not_reviewable(request_):
    parent = Product.objects.create(slug="parent", active=False)
    variant = Product.objects.create(slug="variant", sub_type=VARIANT, parent=parent, active=True)

    assert not is_reviewable(request_, variant)


def test_an_object_that_is_not_a_product_is_reviewable(request_):
    """A shop may list further models in REVIEWS_MODELS; they have no ``is_active``."""
    assert is_reviewable(request_, Page(title="About"))
