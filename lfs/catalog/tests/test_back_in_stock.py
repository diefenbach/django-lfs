"""Back-in-stock notifications from the customer's side: subscribing on a product that is not deliverable (double
opt-in), confirming and cancelling through the links of the mails, and the one mail that goes out when the product
is deliverable again. Everything runs through the shop's real URLs and a real product save; the mails land in
Django's test outbox."""

import datetime
import logging
import re

import pytest
from django.core import mail
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from lfs.catalog.models import BackInStockSubscription, Product
from lfs.catalog.settings import PRODUCT_WITH_VARIANTS, VARIANT

pytestmark = pytest.mark.django_db

JSON = {"HTTP_ACCEPT": "application/json"}


@pytest.fixture(autouse=True)
def shop(shop):
    """The default shop with back-in-stock notifications on and a fixed sender address."""
    shop.from_email = "shop@example.com"
    shop.back_in_stock_notifications = True
    shop.save()
    return shop


@pytest.fixture
def lamp() -> Product:
    """An active lamp that is not deliverable."""
    return Product.objects.create(name="Lamp", slug="lamp", active=True, deliverable=False, price=10)


def subscribe(client, product_id: object, email: str = "jane@example.com", json: bool = True):
    data = {"back_in_stock_product_id": product_id, "back_in_stock_email": email}
    return client.post(reverse("lfs_back_in_stock_subscribe"), data, **(JSON if json else {}))


def confirmed(product: Product, email: str = "jane@example.com") -> BackInStockSubscription:
    return BackInStockSubscription.objects.create(product=product, email=email, confirmed=timezone.now())


def make_deliverable(product: Product, django_capture_on_commit_callbacks) -> None:
    """Save ``product`` as deliverable and run what waits for the commit, as a request's transaction would."""
    product.deliverable = True
    with django_capture_on_commit_callbacks(execute=True):
        product.save()


# Subscribing


def test_subscribing_stores_an_unconfirmed_subscription_and_sends_the_confirmation_mail(client, lamp, shop):
    response = subscribe(client, lamp.id, " Jane@Example.com ")

    assert response.status_code == 200
    assert response.json()["ok"] is True
    subscription = BackInStockSubscription.objects.get()
    assert (subscription.product, subscription.email, subscription.confirmed) == (lamp, "jane@example.com", None)
    assert len(mail.outbox) == 1
    message = mail.outbox[0]
    assert (message.to, message.from_email) == (["jane@example.com"], "shop@example.com")
    assert "Lamp" in message.subject
    confirm_url = "http://testserver" + reverse("lfs_back_in_stock_confirm", args=[subscription.token])
    unsubscribe_url = "http://testserver" + reverse("lfs_back_in_stock_unsubscribe", args=[subscription.token])
    assert confirm_url in message.body and unsubscribe_url in message.body
    html = message.alternatives[0][0]
    assert confirm_url in html and unsubscribe_url in html
    assert "This e-mail was sent automatically from" in html  # LFS's mail layout


def test_without_javascript_the_answer_is_a_message_on_the_product_page(client, lamp):
    response = subscribe(client, lamp.id, json=False)

    assert response.status_code == 302
    assert response["Location"] == lamp.get_absolute_url()
    page = client.get(response["Location"]).content.decode()
    assert "Please check your inbox." in page


@pytest.mark.parametrize("email", ["", "jane", "jane@", "<script>@example.com"])
def test_an_invalid_address_is_refused(client, lamp, email):
    response = subscribe(client, lamp.id, email)

    assert response.status_code == 400
    assert response.json() == {"ok": False, "message": "Please enter a valid e-mail address."}
    assert not BackInStockSubscription.objects.exists()
    assert mail.outbox == []


def test_an_invalid_address_without_javascript_goes_back_to_the_product_with_the_error(client, lamp):
    response = subscribe(client, lamp.id, "jane", json=False)

    assert response["Location"] == lamp.get_absolute_url()
    assert "Please enter a valid e-mail address." in client.get(response["Location"]).content.decode()


@pytest.mark.parametrize("product_id", ["", "0", "abc", "999999"])
def test_an_unknown_product_is_refused(client, lamp, product_id):
    response = subscribe(client, product_id)

    assert response.status_code == 400
    assert response.json()["ok"] is False
    assert not BackInStockSubscription.objects.exists()


def test_an_inactive_product_is_refused(client, lamp):
    lamp.active = False
    lamp.save()

    response = subscribe(client, lamp.id)

    assert response.status_code == 400
    assert not BackInStockSubscription.objects.exists()
    assert mail.outbox == []


def test_a_deliverable_product_is_refused(client, lamp):
    lamp.deliverable = True
    lamp.save()

    response = subscribe(client, lamp.id)

    assert response.json() == {"ok": False, "message": "This product is deliverable."}
    assert not BackInStockSubscription.objects.exists()


def test_a_product_out_of_stock_can_be_subscribed_to(client, shop):
    product = Product.objects.create(
        name="Vase", slug="vase", active=True, deliverable=True, manage_stock_amount=True, stock_amount=0
    )

    response = subscribe(client, product.id)

    assert response.json()["ok"] is True
    assert BackInStockSubscription.objects.filter(product=product).exists()


def test_the_shop_switch_off_refuses_subscriptions(client, lamp, shop):
    shop.back_in_stock_notifications = False
    shop.save()

    response = subscribe(client, lamp.id)

    assert response.status_code == 400
    assert response.json()["ok"] is False
    assert not BackInStockSubscription.objects.exists()
    assert mail.outbox == []


def test_a_get_is_refused(client, lamp):
    response = client.get(reverse("lfs_back_in_stock_subscribe"))

    assert response.status_code == 405


def test_the_answer_does_not_tell_whether_the_address_was_subscribed_before(client, lamp):
    first = subscribe(client, lamp.id, "new@example.com").json()
    confirmed(lamp, "known@example.com")

    again = subscribe(client, lamp.id, "known@example.com").json()

    assert again == first
    assert BackInStockSubscription.objects.filter(email="known@example.com").count() == 1


def test_a_confirmed_subscription_gets_a_mail_that_it_is_on_the_list_and_no_confirmation_mail(client, lamp, shop):
    """The shop's answer cannot tell (see above); the mail tells only the owner of the address."""
    subscription = confirmed(lamp)

    subscribe(client, lamp.id)

    assert len(mail.outbox) == 1
    message = mail.outbox[0]
    assert (message.to, message.from_email) == (["jane@example.com"], "shop@example.com")
    assert message.subject == "You are already on the list for Lamp"
    unsubscribe_url = "http://testserver" + reverse("lfs_back_in_stock_unsubscribe", args=[subscription.token])
    html = message.alternatives[0][0]
    assert unsubscribe_url in message.body and unsubscribe_url in html
    assert "/back-in-stock/confirm/" not in message.body + html
    assert "This e-mail was sent automatically from" in html  # LFS's mail layout
    subscription.refresh_from_db()
    assert subscription.confirmed is not None


def test_subscribing_again_after_the_notification_starts_over_with_a_new_confirmation(client, lamp):
    subscription = confirmed(lamp)
    BackInStockSubscription.objects.filter(pk=subscription.pk).update(notified=timezone.now())
    answer_for_a_new_address = subscribe(client, lamp.id, "new@example.com").json()
    mail.outbox.clear()

    answer = subscribe(client, lamp.id).json()

    again = BackInStockSubscription.objects.get(pk=subscription.pk)
    assert (again.confirmed, again.notified) == (None, None)
    assert again.token != subscription.token
    assert answer == answer_for_a_new_address
    assert len(mail.outbox) == 1
    assert "/back-in-stock/confirm/" + again.token in mail.outbox[0].body


def test_subscribing_again_before_confirming_sends_the_same_link_again(client, lamp):
    subscribe(client, lamp.id)
    subscribe(client, lamp.id)

    token = BackInStockSubscription.objects.get().token
    assert len(mail.outbox) == 2
    assert all(token in message.body for message in mail.outbox)


def test_a_failing_mail_server_is_logged_and_the_customer_gets_the_answer(client, lamp, settings, caplog):
    settings.EMAIL_BACKEND = "lfs.mail.tests.test_mail.FailingBackend"

    with caplog.at_level(logging.ERROR, logger="lfs.mail.utils"):
        response = subscribe(client, lamp.id)

    assert response.json()["ok"] is True
    assert caplog.records and caplog.records[0].exc_info is not None  # with its traceback


# Confirming and cancelling: the links of the mails open a page with a button; only its POST acts, so a mail
# scanner that opens the links confirms or cancels nothing.


def post_button(client: Client, url: str):
    """Open ``url`` and press the page's button, sending its form with the CSRF token as a browser does."""
    page = client.get(url).content.decode()
    form = re.search(r'<form[^>]*method="post"[^>]*action="([^"]*)"[^>]*>(.*?)</form>', page, re.S)
    token = re.search(r'name="csrfmiddlewaretoken" value="([^"]+)"', form[2])[1]
    return client.post(form[1], {"csrfmiddlewaretoken": token})


def test_opening_the_confirmation_link_confirms_nothing(client, lamp):
    subscription = BackInStockSubscription.objects.create(product=lamp, email="jane@example.com")

    response = client.get(reverse("lfs_back_in_stock_confirm", args=[subscription.token]))

    assert response.status_code == 200
    subscription.refresh_from_db()
    assert subscription.confirmed is None
    assert "Confirm" in response.content.decode()


def test_the_button_of_the_confirmation_page_confirms_the_subscription():
    """Through a client that checks the CSRF token, as the shop does."""
    client = Client(enforce_csrf_checks=True)
    lamp = Product.objects.create(name="Lamp", slug="lamp", active=True, deliverable=False, price=10)
    subscription = BackInStockSubscription.objects.create(product=lamp, email="jane@example.com")

    response = post_button(client, reverse("lfs_back_in_stock_confirm", args=[subscription.token]))

    assert response.status_code == 200
    subscription.refresh_from_db()
    assert subscription.confirmed is not None
    content = response.content.decode()
    assert "We will notify you as soon as Lamp is deliverable again." in content
    assert reverse("lfs_back_in_stock_unsubscribe", args=[subscription.token]) in content


def test_a_post_without_the_csrf_token_confirms_nothing(lamp):
    subscription = BackInStockSubscription.objects.create(product=lamp, email="jane@example.com")

    response = Client(enforce_csrf_checks=True).post(reverse("lfs_back_in_stock_confirm", args=[subscription.token]))

    assert response.status_code == 403
    subscription.refresh_from_db()
    assert subscription.confirmed is None


def test_confirming_twice_keeps_the_first_date(client, lamp):
    subscription = BackInStockSubscription.objects.create(
        product=lamp, email="jane@example.com", confirmed=timezone.now() - datetime.timedelta(days=3)
    )
    first = subscription.confirmed

    client.post(reverse("lfs_back_in_stock_confirm", args=[subscription.token]))

    subscription.refresh_from_db()
    assert subscription.confirmed == first


@pytest.mark.parametrize("method", ["get", "post"])
def test_an_unknown_confirmation_token_is_not_found(client, lamp, method):
    response = getattr(client, method)(reverse("lfs_back_in_stock_confirm", args=["unknown"]))

    assert response.status_code == 404


def test_opening_the_cancel_link_deletes_nothing(client, lamp):
    subscription = confirmed(lamp)

    response = client.get(reverse("lfs_back_in_stock_unsubscribe", args=[subscription.token]))

    assert response.status_code == 200
    assert BackInStockSubscription.objects.filter(pk=subscription.pk).exists()
    assert "Unsubscribe" in response.content.decode()


def test_the_button_of_the_cancel_page_deletes_the_subscription(lamp):
    subscription = confirmed(lamp)

    response = post_button(
        Client(enforce_csrf_checks=True), reverse("lfs_back_in_stock_unsubscribe", args=[subscription.token])
    )

    assert response.status_code == 200
    assert not BackInStockSubscription.objects.exists()
    content = response.content.decode()
    assert "Your e-mail address has been deleted." in content
    assert lamp.get_absolute_url() in content


def test_a_cancel_post_without_the_csrf_token_deletes_nothing(lamp):
    subscription = confirmed(lamp)

    response = Client(enforce_csrf_checks=True).post(
        reverse("lfs_back_in_stock_unsubscribe", args=[subscription.token])
    )

    assert response.status_code == 403
    assert BackInStockSubscription.objects.exists()


def test_an_unknown_cancel_token_shows_the_same_pages(client, lamp):
    """The pages do not tell whether a subscription exists: it may be gone already."""
    known = confirmed(lamp)
    url = reverse("lfs_back_in_stock_unsubscribe", args=["unknown"])
    known_url = reverse("lfs_back_in_stock_unsubscribe", args=[known.token])

    def page(u: str) -> str:
        return re.sub(r'name="csrfmiddlewaretoken" value="[^"]+"', "", client.get(u).content.decode())

    unknown_page, known_page = page(url), page(known_url)
    response = client.post(url)

    assert unknown_page == known_page.replace(known_url, url)
    assert response.status_code == 200
    assert "Your e-mail address has been deleted." in response.content.decode()
    assert BackInStockSubscription.objects.exists()


# The back-in-stock mail


def test_a_product_that_becomes_deliverable_mails_its_confirmed_subscriptions_once(
    lamp, django_capture_on_commit_callbacks
):
    confirmed(lamp, "jane@example.com")
    BackInStockSubscription.objects.create(product=lamp, email="unconfirmed@example.com")

    make_deliverable(lamp, django_capture_on_commit_callbacks)

    assert [message.to for message in mail.outbox] == [["jane@example.com"]]
    message = mail.outbox[0]
    assert message.subject == "Lamp is deliverable again"
    assert message.from_email == "shop@example.com"
    assert "https://example.com/product/lamp/" in message.body
    assert "https://example.com/product/lamp/" in message.alternatives[0][0]
    assert "Your e-mail address will be deleted in 30 days." in message.body
    assert "Your e-mail address will be deleted in 30 days." in message.alternatives[0][0]
    # Kept, marked as notified; the unconfirmed one waits as it was.
    assert [(s.email, s.notified is not None) for s in BackInStockSubscription.objects.order_by("email")] == [
        ("jane@example.com", True),
        ("unconfirmed@example.com", False),
    ]

    with django_capture_on_commit_callbacks(execute=True):
        lamp.save()  # saved again: nobody is left to notify

    assert len(mail.outbox) == 1


def test_a_notified_subscription_gets_no_second_mail_when_the_product_comes_back_again(
    lamp, django_capture_on_commit_callbacks
):
    confirmed(lamp)
    make_deliverable(lamp, django_capture_on_commit_callbacks)
    lamp.deliverable = False
    lamp.save()

    make_deliverable(lamp, django_capture_on_commit_callbacks)

    assert len(mail.outbox) == 1


def test_a_product_that_stays_not_deliverable_sends_nothing(lamp, django_capture_on_commit_callbacks):
    confirmed(lamp)

    with django_capture_on_commit_callbacks(execute=True):
        lamp.save()

    assert mail.outbox == []
    assert BackInStockSubscription.objects.exists()


def test_an_inactive_product_that_becomes_deliverable_sends_nothing(lamp, django_capture_on_commit_callbacks):
    confirmed(lamp)
    lamp.active = False

    make_deliverable(lamp, django_capture_on_commit_callbacks)

    assert mail.outbox == []
    assert BackInStockSubscription.objects.exists()


def test_with_the_shop_switch_off_no_mail_goes_out_and_the_subscriptions_wait(
    lamp, shop, django_capture_on_commit_callbacks
):
    confirmed(lamp)
    shop.back_in_stock_notifications = False
    shop.save()

    make_deliverable(lamp, django_capture_on_commit_callbacks)

    assert mail.outbox == []
    assert BackInStockSubscription.objects.exists()


def test_the_mail_waits_for_the_commit(lamp, django_capture_on_commit_callbacks):
    """A rolled back save must not tell the customer the product is back."""
    confirmed(lamp)
    lamp.deliverable = True

    with django_capture_on_commit_callbacks(execute=False) as callbacks:
        lamp.save()

    assert mail.outbox == []
    assert len(callbacks) == 1


def test_stock_coming_in_makes_a_managed_product_deliverable(shop, django_capture_on_commit_callbacks):
    vase = Product.objects.create(name="Vase", slug="vase", active=True, manage_stock_amount=True, stock_amount=0)
    confirmed(vase)

    vase.stock_amount = 3
    with django_capture_on_commit_callbacks(execute=True):
        vase.save()

    assert [message.subject for message in mail.outbox] == ["Vase is deliverable again"]
    assert BackInStockSubscription.objects.get().notified is not None


def test_selling_stock_away_sends_nothing(shop, django_capture_on_commit_callbacks):
    """decrease_stock_amount saves an F() expression; the product is read again from the database."""
    vase = Product.objects.create(name="Vase", slug="vase", active=True, manage_stock_amount=True, stock_amount=1)
    BackInStockSubscription.objects.create(product=vase, email="jane@example.com", confirmed=timezone.now())
    Product.objects.filter(pk=vase.pk).update(stock_amount=1)

    with django_capture_on_commit_callbacks(execute=True):
        vase.decrease_stock_amount(1)

    assert mail.outbox == []
    assert BackInStockSubscription.objects.exists()


def test_saving_the_parent_notifies_the_subscriptions_of_its_variants(shop, django_capture_on_commit_callbacks):
    """A variant is deliverable only while its parent is; making the parent deliverable brings the variant back."""
    shirt = Product.objects.create(
        name="Shirt", slug="shirt", sub_type=PRODUCT_WITH_VARIANTS, active=True, deliverable=False
    )
    red = Product.objects.create(
        name="Red shirt", slug="red", sub_type=VARIANT, parent=shirt, active=True, active_name=True, deliverable=True
    )
    blue = Product.objects.create(
        name="Blue shirt", slug="blue", sub_type=VARIANT, parent=shirt, active=True, active_name=True, deliverable=False
    )
    confirmed(red, "red@example.com")
    confirmed(blue, "blue@example.com")

    make_deliverable(shirt, django_capture_on_commit_callbacks)

    assert [(message.to, message.subject) for message in mail.outbox] == [
        (["red@example.com"], "Red shirt is deliverable again")
    ]
    assert list(BackInStockSubscription.objects.filter(notified=None).values_list("email", flat=True)) == [
        "blue@example.com"
    ]


def test_a_failing_mail_server_keeps_the_subscription_for_the_next_save(
    lamp, settings, caplog, django_capture_on_commit_callbacks
):
    settings.EMAIL_BACKEND = "lfs.mail.tests.test_mail.FailingBackend"
    confirmed(lamp)

    with caplog.at_level(logging.ERROR, logger="lfs.mail.utils"):
        make_deliverable(lamp, django_capture_on_commit_callbacks)

    assert caplog.records and caplog.records[0].exc_info is not None
    assert BackInStockSubscription.objects.get().notified is None  # tried again on the next save
