"""A product with variants whose type the manager changed to standard or configurable: the shop sells the product
as its new type, and its variants, which stay stored, can no longer be found, opened or bought."""

from types import SimpleNamespace

import pytest
from django.template import Context
from django.urls import reverse

from lfs.cart.models import CartItem
from lfs.catalog.models import Category, Product
from lfs.catalog.settings import CONFIGURABLE_PRODUCT, PRODUCT_WITH_VARIANTS, STANDARD_PRODUCT, VARIANT
from lfs.marketing.models import FeaturedProduct, Topseller
from lfs.portlet.models import FeaturedPortlet, TopsellerPortlet

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("shop", "media_root")]


@pytest.fixture(params=[STANDARD_PRODUCT, CONFIGURABLE_PRODUCT])
def lamp(request) -> SimpleNamespace:
    """A lamp in the category Lights that had a variant "Brass lamp" (its default variant) and is now of the type
    given by the parameter."""
    lamp = Product.objects.create(
        name="Lamp", slug="lamp", price=20, sub_type=PRODUCT_WITH_VARIANTS, active=True, description="A lamp"
    )
    brass = Product.objects.create(
        name="Brass lamp",
        slug="brass-lamp",
        price=30,
        sub_type=VARIANT,
        parent=lamp,
        active=True,
        description="Made of shiny brass",
    )
    lamp.default_variant = brass
    lamp.sub_type = request.param
    lamp.save()
    lights = Category.objects.create(name="Lights", slug="lights")
    lights.products.add(lamp)
    return SimpleNamespace(product=lamp, variant=brass, category=lights)


def add_to_cart(client, product: Product) -> list[Product]:
    """Put ``product`` into the cart as the product page does; return the products in the cart."""
    client.post(reverse("lfs_add_to_cart"), {"action": "add-to-cart", "product_id": product.pk, "quantity": 1})
    return [item.product for item in CartItem.objects.all()]


class TestTheProductItself:
    def test_its_page_shows_the_product_not_the_former_variant(self, client, lamp):
        response = client.get(reverse("lfs_product", args=["lamp"]))
        html = response.content.decode()

        assert response.status_code == 200
        assert "A lamp" in html
        assert "Brass lamp" not in html and "shiny brass" not in html

    def test_its_category_lists_it_with_its_own_link(self, client, lamp):
        html = client.get(reverse("lfs_category", args=["lights"])).content.decode()

        assert 'href="/product/lamp/"' in html
        assert "brass-lamp" not in html

    def test_it_goes_into_the_cart_itself(self, client, lamp):
        assert add_to_cart(client, lamp.product) == [lamp.product]


class TestItsFormerVariants:
    def test_their_page_is_not_found(self, client, lamp):
        assert client.get(reverse("lfs_product", args=["brass-lamp"])).status_code == 404

    def test_they_cannot_be_added_to_the_cart(self, client, lamp):
        assert add_to_cart(client, lamp.variant) == []

    def test_the_search_does_not_find_the_product_by_the_text_of_a_former_variant(self, client, lamp):
        assert "Lamp" not in client.get(reverse("lfs_search"), {"q": "shiny"}).content.decode()
        assert "Lamp" not in client.get(reverse("lfs_livesearch"), {"q": "shiny"}).content.decode()

    def test_the_search_still_finds_the_product_by_its_own_text(self, client, lamp):
        assert 'href="/product/lamp/"' in client.get(reverse("lfs_search"), {"q": "lamp"}).content.decode()

    def test_the_topseller_portlet_leaves_them_out(self, request_, lamp):
        Topseller.objects.create(product=lamp.variant)

        assert "brass-lamp" not in TopsellerPortlet(title="Best", limit=5).render(Context({"request": request_}))

    def test_the_featured_portlet_leaves_them_out(self, request_, lamp):
        FeaturedProduct.objects.create(product=lamp.variant)

        assert "brass-lamp" not in FeaturedPortlet(title="Featured", limit=5).render(Context({"request": request_}))
