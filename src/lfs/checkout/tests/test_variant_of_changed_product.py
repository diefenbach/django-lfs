"""A customer has a variant in the cart, then the manager changes its product's type away from "Product with
variants": the variant falls under the rule for products that are no longer active. The cart and the checkout leave
it out, and the customer can still buy the rest or is told that the cart is empty."""

import pytest
from django.contrib.messages import get_messages
from django.urls import reverse

from lfs.cart.models import Cart, CartItem
from lfs.catalog.models import Product
from lfs.catalog.settings import CONFIGURABLE_PRODUCT, PRODUCT_WITH_VARIANTS, STANDARD_PRODUCT, VARIANT
from lfs.order.models import Order


@pytest.fixture
def brass_lamp(customer, tax) -> Product:
    """A variant for 30 of the product with variants "Lamp", in the customer's cart next to the spade."""
    lamp = Product.objects.create(
        name="Lamp", slug="lamp", price=20, tax=tax, sub_type=PRODUCT_WITH_VARIANTS, active=True
    )
    brass = Product.objects.create(
        name="Brass lamp", slug="brass-lamp", price=30, sub_type=VARIANT, parent=lamp, active=True, active_price=True
    )
    CartItem.objects.create(cart=Cart.objects.get(user=customer.user), product=brass, amount=1)
    return brass


def change_type(variant: Product, sub_type: str) -> None:
    """Change the type of the variant's product, as the data tab of the management does."""
    lamp = variant.parent
    lamp.sub_type = sub_type
    lamp.save()


@pytest.mark.parametrize(
    "sub_type, slugs, total",
    [
        (PRODUCT_WITH_VARIANTS, ["spade", "brass-lamp"], 130.0),
        (STANDARD_PRODUCT, ["spade"], 100.0),
        (CONFIGURABLE_PRODUCT, ["spade"], 100.0),
    ],
)
def test_the_cart_page_shows_the_variant_only_while_its_product_has_variants(
    customer_client, brass_lamp, sub_type, slugs, total
):
    customer_client.get(reverse("lfs_cart"))  # the cart's items are cached before the change
    change_type(brass_lamp, sub_type)

    response = customer_client.get(reverse("lfs_cart"))

    assert response.status_code == 200
    assert [i["product"].slug for i in response.context["cart_items"]] == slugs
    assert response.context["cart"].get_price_gross(response.wsgi_request) == total


@pytest.mark.parametrize("sub_type", [STANDARD_PRODUCT, CONFIGURABLE_PRODUCT])
def test_the_order_leaves_the_variant_out(customer_client, brass_lamp, sub_type):
    change_type(brass_lamp, sub_type)

    response = customer_client.post(reverse("lfs_checkout_check_and_pay"), {"confirm_toc": "on"})

    assert response["Location"] == reverse("lfs_thank_you")
    order = Order.objects.get()
    assert [i.product.slug for i in order.items.all()] == ["spade"]
    assert order.price == 101.0  # the spade and shipping


def test_with_only_the_variant_in_the_cart_no_order_is_placed(customer_client, customer, product, brass_lamp):
    CartItem.objects.filter(product=product).delete()
    change_type(brass_lamp, STANDARD_PRODUCT)

    cart_page = customer_client.get(reverse("lfs_cart"))
    response = customer_client.post(reverse("lfs_checkout_check_and_pay"), {"confirm_toc": "on"})

    assert cart_page.status_code == 200
    assert "Your Cart is empty" in cart_page.content.decode()
    assert response["Location"] == reverse("lfs_cart")
    assert [str(m) for m in get_messages(response.wsgi_request)] == ["Your cart is empty, no order has been placed."]
    assert not Order.objects.exists()


def test_a_variant_of_a_deactivated_product_is_left_out_as_well(customer_client, brass_lamp):
    lamp = brass_lamp.parent
    lamp.active = False
    lamp.save()

    response = customer_client.get(reverse("lfs_cart"))

    assert [i["product"].slug for i in response.context["cart_items"]] == ["spade"]
