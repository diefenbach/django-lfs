"""Back-in-stock notifications: the form on the product page of a product that is not deliverable (shop switch
``back_in_stock_notifications``), its German texts, the choice of a variant, and the confirm and unsubscribe pages in the
shop's frame."""

import re

import pytest
from django.core.management import call_command
from django.urls import reverse
from django.utils import translation

from lfs.catalog.models import BackInStockSubscription, Product
from lfs.catalog.settings import PRODUCT_WITH_VARIANTS, VARIANT
from lfs.core.models import Shop
from lfs.core.utils import get_default_shop


def notices(html: str) -> list[str]:
    """Return the texts of the message alerts on a page, without their markup (such as the close button)."""
    return [
        re.sub(r"<[^>]+>", "", text).strip()
        for text in re.findall(r'class="shop-message[^"]*"[^>]*>(.*?)</div>', html, re.S)
    ]


pytestmark = pytest.mark.django_db

FORM = '<div class="back-in-stock"'
HINT = "Please choose another variant."


@pytest.fixture(autouse=True)
def shop(db) -> Shop:
    """The default shop with back-in-stock notifications on and a privacy page."""
    call_command("loaddata", "lfs_shop.xml", verbosity=0)
    shop = get_default_shop()
    shop.back_in_stock_notifications = True
    shop.privacy_policy_url = "/page/datenschutz/"
    shop.from_email = "shop@example.com"
    shop.save()
    return shop


@pytest.fixture
def lamp() -> Product:
    """An active lamp that is not deliverable."""
    return Product.objects.create(name="Lamp", slug="lamp", active=True, deliverable=False, price=10)


def page(client, product: Product) -> str:
    return client.get(product.get_absolute_url()).content.decode()


def form_of(html: str) -> str:
    """The back-in-stock form of ``html``: from its box to the end of the product form."""
    return html.split(FORM, 1)[1].split("</form>", 1)[0]


def shirt_with(deliverable_sibling: bool) -> Product:
    """A shirt whose green variant is not deliverable; its red one is when ``deliverable_sibling``."""
    shirt = Product.objects.create(
        name="Shirt", slug="shirt", sub_type=PRODUCT_WITH_VARIANTS, active=True, deliverable=True, price=10
    )
    Product.objects.create(
        name="Red",
        slug="red",
        sub_type=VARIANT,
        parent=shirt,
        active=True,
        deliverable=deliverable_sibling,
        variant_position=1,
    )
    return Product.objects.create(
        name="Green", slug="green", sub_type=VARIANT, parent=shirt, active=True, deliverable=False, variant_position=2
    )


# The form on the product page


def test_a_product_that_is_not_deliverable_offers_the_form_instead_of_the_cart_button(client, lamp):
    html = page(client, lamp)

    assert 'value="add-to-cart"' not in html
    form = form_of(html)
    assert f'name="back_in_stock_product_id" value="{lamp.id}"' in form
    assert re.search(r'<input[^>]*type="email"[^>]*name="back_in_stock_email"', form)
    assert f'formaction="{reverse("lfs_back_in_stock_subscribe")}"' in form
    assert 'href="/page/datenschutz/"' in form


def test_the_form_speaks_german(client, lamp):
    """The form's texts are new strings of the theme: its German catalog must carry them."""
    with translation.override("de"):
        form = form_of(page(client, lamp))

    assert "E-Mail erhalten, sobald dieses Produkt wieder lieferbar ist" in form
    assert "Benachrichtigen" in form
    assert ">Datenschutz<" in form


def test_a_variant_with_deliverable_siblings_asks_once_to_choose_another_and_offers_the_form(client):
    green = shirt_with(deliverable_sibling=True)
    Product.objects.create(
        name="Blue",
        slug="blue",
        sub_type=VARIANT,
        parent=green.parent,
        active=True,
        deliverable=True,
        variant_position=3,
    )

    html = page(client, green)

    assert html.count(HINT) == 1
    assert f'name="back_in_stock_product_id" value="{green.id}"' in form_of(html)


def test_a_variant_without_a_deliverable_sibling_offers_only_the_form(client):
    """Choosing another variant does not help when none is deliverable; the page must not ask for it."""
    green = shirt_with(deliverable_sibling=False)

    html = page(client, green)

    assert HINT not in html
    assert f'name="back_in_stock_product_id" value="{green.id}"' in form_of(html)


# Subscribing


# Confirm and unsubscribe pages


@pytest.fixture
def subscription(lamp) -> BackInStockSubscription:
    return BackInStockSubscription.objects.create(product=lamp, email="jane@example.com")


def test_the_confirm_link_shows_the_shop_s_page_and_confirms_only_by_post(client, subscription):
    url = reverse("lfs_back_in_stock_confirm", args=[subscription.token])

    html = client.get(url).content.decode()

    assert '<main id="content">' in html  # the theme's base
    assert "lfs_theme/js/back_in_stock.js" in html
    assert f'<form method="post" action="{url}">' in html  # the button without JavaScript
    subscription.refresh_from_db()
    assert subscription.confirmed is None

    html = client.post(url).content.decode()

    assert "We will notify you as soon as Lamp is deliverable again." in html
    assert '<main id="content">' in html
    subscription.refresh_from_db()
    assert subscription.confirmed is not None


def test_the_unsubscribe_link_shows_the_shop_s_page_and_deletes_only_by_post(client, subscription, lamp):
    url = reverse("lfs_back_in_stock_unsubscribe", args=[subscription.token])

    html = client.get(url).content.decode()

    assert '<main id="content">' in html
    assert f'<form method="post" action="{url}">' in html
    assert BackInStockSubscription.objects.exists()

    html = client.post(url).content.decode()

    assert '<main id="content">' in html
    assert "Your e-mail address has been deleted." in html
    assert f'href="{lamp.get_absolute_url()}"' in html
    assert not BackInStockSubscription.objects.exists()
