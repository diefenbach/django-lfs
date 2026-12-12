"""Rating mails sent from the management, rendered with this theme's templates."""

import datetime

import pytest
from django.contrib.contenttypes.models import ContentType
from django.contrib.sites.models import Site
from django.core import mail
from django.core.management import call_command
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone

from lfs.addresses.models import Address
from lfs.catalog.models import Image, Product
from lfs.core.utils import get_default_shop
from lfs.order.models import Order, OrderItem
from lfs.order.settings import CLOSED
from lfs.theme.tests.test_product_images import png


@pytest.fixture
def manager(client, admin_user, db):
    """A test client logged in as a shop manager of the demo shop."""
    call_command("loaddata", "lfs_shop.xml", verbosity=0)
    client.force_login(admin_user)
    return client


def closed_order(*products: Product, firstname: str = "", lastname: str = "") -> Order:
    """Create an order of the products that was closed long enough ago to get a rating mail."""
    address = Address.objects.create()
    order = Order.objects.create(
        invoice_address=address,
        shipping_address=address,
        customer_email="customer@example.com",
        customer_firstname=firstname,
        customer_lastname=lastname,
        state=CLOSED,
    )
    Order.objects.filter(pk=order.pk).update(state_modified=timezone.now() - datetime.timedelta(days=20))
    for product in products:
        OrderItem.objects.create(order=order, product=product, product_name=product.name, product_amount=1)
    return order


def test_rating_mail_links_to_the_review_form_on_the_shops_domain(manager, settings):
    Site.objects.filter(id=settings.SITE_ID).update(domain="shop.example")
    lamp = Product.objects.create(name="Lamp", slug="lamp")
    closed_order(lamp)

    manager.post(reverse("lfs_send_rating_mails"))

    [message] = mail.outbox
    url = "https://shop.example" + reverse("reviews_add", args=[ContentType.objects.get_for_model(Product).id, lamp.id])
    assert f"Lamp: {url}" in message.body
    assert f'href="{url}"' in message.alternatives[0][0]


def test_rating_mail_skips_a_deleted_product(manager):
    """An order item keeps its name when its product is deleted; the mail used to list it with a dead review link."""
    lamp = Product.objects.create(name="Lamp", slug="lamp")
    chair = Product.objects.create(name="Chair", slug="chair")
    closed_order(lamp, chair)
    chair_link = reverse("reviews_add", args=[ContentType.objects.get_for_model(Product).id, chair.id])
    chair.delete()

    manager.post(reverse("lfs_send_rating_mails"))

    [message] = mail.outbox
    lamp_link = reverse("reviews_add", args=[ContentType.objects.get_for_model(Product).id, lamp.id])
    html = message.alternatives[0][0]
    assert lamp_link in message.body and lamp_link in html
    assert "Chair" not in message.body and chair_link not in message.body
    assert "Chair" not in html and chair_link not in html


def test_rating_mail_links_in_the_theme_accent_under_the_shop_name(manager):
    """Catches the rating mail left out of the shared mail layout: it would go out unstyled, without the shop's name
    on top and with links that ignore the theme's colours."""
    lamp = Product.objects.create(name="Lamp", slug="lamp")
    closed_order(lamp)

    manager.post(reverse("lfs_send_rating_mails"))

    [message] = mail.outbox
    html = message.alternatives[0][0]
    accent = render_to_string("lfs/mail/mail_colors.css").split("--primary:")[1].split(";")[0].strip()
    assert f'style="color:{accent};font-weight:bold;">Lamp</a>' in html
    assert get_default_shop().name in html


def test_rating_mail_shows_names_unescaped_in_the_text_part(manager):
    """The text part is plain text: "Tom & Jerry's" must not arrive as "Tom &amp; Jerry&#x27;s"; the HTML part
    still escapes it."""
    name = "Tom & Jerry's"
    shop = get_default_shop()
    shop.name = name
    shop.save()
    closed_order(Product.objects.create(name=name, slug="lamp"))

    manager.post(reverse("lfs_send_rating_mails"))

    [message] = mail.outbox
    assert f"{name}: http" in message.body
    assert f"sent automatically from {name}" in message.body
    assert "&amp;" not in message.body and "&#x27;" not in message.body
    assert "Tom &amp; Jerry&#x27;s" in message.alternatives[0][0]


def test_rating_mail_shows_the_product_image(manager, settings, tmp_path):
    """Customers recognise what they bought by its picture; the mail used to list bare names."""
    settings.MEDIA_ROOT = tmp_path
    Site.objects.filter(id=settings.SITE_ID).update(domain="shop.example")
    lamp = Product.objects.create(name="Lamp", slug="lamp")
    Image(content=lamp, title="Lamp", position=0).image.save("lamp.png", png(200, 150))
    chair = Product.objects.create(name="Chair", slug="chair")
    closed_order(lamp, chair)

    manager.post(reverse("lfs_send_rating_mails"))

    [message] = mail.outbox
    html = message.alternatives[0][0]
    assert f'<img src="https://shop.example{lamp.get_image().image.url_100x100}" alt="Lamp"' in html
    assert 'alt="Chair"' not in html


def test_rating_mail_shows_the_day_of_the_order(manager):
    """Without the date customers of several orders cannot tell which purchase the mail is about."""
    lamp = Product.objects.create(name="Lamp", slug="lamp")
    order = closed_order(lamp)
    Order.objects.filter(pk=order.pk).update(created=datetime.datetime(2026, 11, 3, 10, 0, tzinfo=datetime.UTC))

    manager.post(reverse("lfs_send_rating_mails"))

    [message] = mail.outbox
    assert "Bought on Nov. 3, 2026" in message.body
    assert "Bought on Nov. 3, 2026" in message.alternatives[0][0]


def test_rating_mail_greets_the_customer_by_name(manager):
    """Every other shop mail starts with "Dear <first name> <last name>,"; the rating mail used to start without it."""
    closed_order(Product.objects.create(name="Lamp", slug="lamp"), firstname="Jane", lastname="Doe")

    manager.post(reverse("lfs_send_rating_mails"))

    [message] = mail.outbox
    assert message.body.lstrip().startswith("Dear Jane Doe,")
    assert "Dear Jane Doe," in message.alternatives[0][0]


def test_rating_mail_greets_the_customer_in_german(manager, settings):
    """The salutation reuses the order mails' text, so German shops get it translated."""
    settings.LANGUAGE_CODE = "de"
    closed_order(Product.objects.create(name="Lamp", slug="lamp"), firstname="Jane", lastname="Doe")

    manager.post(reverse("lfs_send_rating_mails"), HTTP_ACCEPT_LANGUAGE="de")

    [message] = mail.outbox
    assert "Sehr geehrte(r) Jane Doe," in message.body
    assert "Sehr geehrte(r) Jane Doe," in message.alternatives[0][0]


@pytest.mark.parametrize(
    "language, thanks",
    [("en", "Thank you in advance!"), ("de", "Vielen Dank im Voraus!")],
)
def test_rating_mail_thanks_the_customer_in_advance_below_the_products(manager, settings, language, thanks):
    settings.LANGUAGE_CODE = language
    lamp = Product.objects.create(name="Lamp", slug="lamp")
    closed_order(lamp)

    manager.post(reverse("lfs_send_rating_mails"))

    [message] = mail.outbox
    link = reverse("reviews_add", args=[ContentType.objects.get_for_model(Product).id, lamp.id])
    html = message.alternatives[0][0]
    for part in (message.body, html):
        assert thanks in part
        assert part.index(link) < part.index(thanks)


def test_rating_mail_keeps_an_image_url_on_another_host_as_it_is(manager, settings, tmp_path):
    """With the media on a CDN (an absolute MEDIA_URL) the shop's domain was put in front of the CDN's URL."""
    settings.MEDIA_ROOT = tmp_path
    settings.MEDIA_URL = "https://cdn.example/media/"
    Site.objects.filter(id=settings.SITE_ID).update(domain="shop.example")
    lamp = Product.objects.create(name="Lamp", slug="lamp")
    Image(content=lamp, title="Lamp", position=0).image.save("lamp.png", png(200, 150))
    closed_order(lamp)

    manager.post(reverse("lfs_send_rating_mails"))

    [message] = mail.outbox
    url = lamp.get_image().image.url_100x100
    assert url.startswith("https://cdn.example/media/")
    assert f'<img src="{url}" alt="Lamp"' in message.alternatives[0][0]
