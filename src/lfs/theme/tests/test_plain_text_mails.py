"""Plain-text mails and the rating mail rendered with the theme's templates."""

import re

import pytest
from django.contrib.auth.models import AnonymousUser
from django.contrib.sessions.middleware import SessionMiddleware
from django.contrib.contenttypes.models import ContentType
from django.contrib.sites.models import Site
from django.core import mail
from django.core.management import call_command
from django.urls import reverse
from django.utils import translation

from lfs.addresses.models import Address
from lfs.catalog.models import Product
from lfs.catalog.settings import VARIANT
from lfs.mail.utils import send_order_received_mail
from lfs.manage.review_mails.services import RatingMailService
from lfs.order.models import Order, OrderItem


@pytest.fixture
def order(db, settings, rf):
    """An order of "Zaun & Tor" by O'Neil, a variant of a gate, and a product deleted since."""
    settings.EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
    call_command("loaddata", "lfs_shop.xml", verbosity=0)
    Site.objects.update_or_create(id=settings.SITE_ID, defaults={"domain": "shop.example", "name": "shop"})
    fence = Product.objects.create(name="Zaun & Tor", slug="zaun-tor", price=10, active=True)
    gate = Product.objects.create(name="Gartentor", slug="gartentor", price=10, active=True)
    variant = Product.objects.create(
        name="Gartentor 1 m", slug="gartentor-1", price=10, active=True, sub_type=VARIANT, parent=gate
    )
    address = Address.objects.create(firstname="Sean", lastname="O'Neil")
    order = Order.objects.create(
        invoice_address=address,
        shipping_address=address,
        price=30,
        customer_firstname="Sean",
        customer_lastname="O'Neil",
        customer_email="sean@example.invalid",
    )
    for product in (fence, variant, None):
        OrderItem.objects.create(
            order=order,
            product=product,
            product_amount=1,
            product_price_gross=10,
            product_name=product.name if product else "Gelöschtes Produkt",
        )
    return order


def test_order_mail_text_keeps_ampersands_and_quotes(order, rf):
    """Without autoescape off, "&" and "'" arrive as HTML entities in the plain-text mail."""
    request = rf.get("/")
    SessionMiddleware(lambda r: None).process_request(request)
    request.user = AnonymousUser()
    with translation.override("de"):
        send_order_received_mail(request, order)

    [message] = [m for m in mail.outbox if m.to == ["sean@example.invalid"]]
    assert "Zaun & Tor" in message.body and "O'Neil" in message.body
    assert "&amp;" not in message.body and "&#x27;" not in message.body


def test_rating_mail_links_each_bought_product_once_and_leaves_out_deleted_ones(order):
    """LFS gives the mail ``order_items`` (a variant as its parent, deleted products left out) and the site's URL."""
    content_type = ContentType.objects.get_for_model(Product)
    fence, gate = Product.objects.get(slug="zaun-tor"), Product.objects.get(slug="gartentor")
    links = {
        f"https://shop.example{reverse('reviews_add', args=(content_type.id, product.id))}": product.name
        for product in (fence, gate)
    }

    content = RatingMailService().generate_email_content(order)

    text_links = dict((url, name.strip()) for name, url in re.findall(r"^\s*(.+): (http\S+)$", content["text"], re.M))
    assert text_links == links
    html_links = dict(re.findall(r'<a href="(http[^"]+)"[^>]*>([^<]+)</a>', content["html"]))
    assert {url: name.replace("&amp;", "&") for url, name in html_links.items()} == links
    assert "Gelöschtes Produkt" not in content["text"] + content["html"]


def test_rating_mail_shows_the_product_image_and_the_day_of_the_order(order, settings, tmp_path):
    """The customer sees which product to review and when they bought it; without an image no empty <img>."""
    from django.utils.formats import date_format
    from lfs.catalog.models import Image
    from lfs.theme.tests.test_product_images import png

    settings.MEDIA_ROOT = tmp_path
    fence = Product.objects.get(slug="zaun-tor")
    image = Image(content=fence, title="Zaun.jpg", position=0)
    image.image.save("zaun.png", png(200, 200))

    with translation.override("de"):
        content = RatingMailService().generate_email_content(order)
        bought_on = f"Gekauft am {date_format(order.created)}"

    assert (
        f'<img src="https://shop.example{fence.get_image().image.url_100x100}" alt="Zaun &amp; Tor"' in content["html"]
    )
    assert 'alt="Gartentor"' not in content["html"]
    assert bought_on in content["text"] and bought_on in content["html"]
