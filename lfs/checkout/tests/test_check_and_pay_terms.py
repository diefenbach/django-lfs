"""Both checkouts (check and pay, one page) place an order only after the customer confirms the terms, if the shop
asks for it."""

import pytest
from django.urls import reverse

from lfs.core.utils import get_default_shop
from lfs.order.models import Order


@pytest.fixture
def shop_requires_terms(shop):
    """Set whether the default shop asks customers to confirm its terms."""

    def require(confirm_toc: bool) -> None:
        shop = get_default_shop()
        shop.confirm_toc = confirm_toc
        shop.save()

    return require


def test_order_is_refused_without_confirmed_terms(customer_client, shop_requires_terms):
    shop_requires_terms(True)

    response = customer_client.post(reverse("lfs_checkout_check_and_pay"), {})

    assert Order.objects.count() == 0
    assert "confirm_toc" in response.context["checkout_form"].errors


def test_the_terms_error_is_a_list_like_every_form_error(customer_client, shop_requires_terms):
    """Callers that send the errors on as JSON (e.g. lfs-stripe) get one shape for all fields."""
    shop_requires_terms(True)

    response = customer_client.post(reverse("lfs_checkout_check_and_pay"), {})

    errors = response.context["checkout_form"].errors.get_json_data()
    assert errors["confirm_toc"] == [{"message": "Please confirm our terms and conditions", "code": ""}]


def test_order_is_placed_with_confirmed_terms(customer_client, shop_requires_terms):
    shop_requires_terms(True)

    response = customer_client.post(reverse("lfs_checkout_check_and_pay"), {"confirm_toc": "on"})

    assert Order.objects.count() == 1
    assert response["Location"] == reverse("lfs_thank_you")


def test_order_is_placed_without_confirmation_when_the_shop_does_not_ask(customer_client, shop_requires_terms):
    shop_requires_terms(False)

    customer_client.post(reverse("lfs_checkout_check_and_pay"), {})

    assert Order.objects.count() == 1


def test_one_page_checkout_asks_for_the_terms_too(customer_client, shop_requires_terms):
    shop_requires_terms(True)

    response = customer_client.post(reverse("lfs_checkout"), {})

    assert Order.objects.count() == 0
    assert "confirm_toc" in response.context["checkout_form"].errors
