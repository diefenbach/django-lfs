"""Rating mails of the management, tested through real requests as a shop manager: which orders get a mail, who
receives it, that a sent mail is not sent again, and that a failed mail is logged and not marked as sent.

The mail texts come from the theme; the tests use minimal templates of their own so that they test django-lfs."""

import datetime
import logging
import re
import smtplib

import pytest
from django.contrib import messages
from django.contrib.messages import get_messages
from django.core import mail
from django.core.mail.backends.locmem import EmailBackend
from django.urls import reverse
from django.utils import timezone
from django.utils.formats import date_format

from reviews.models import Review

from lfs.addresses.models import Address
from lfs.catalog.models import Product
from lfs.core.utils import get_default_shop
from lfs.marketing.models import OrderRatingMail
from lfs.order.models import Order, OrderItem
from lfs.order.settings import CLOSED, SENT, SUBMITTED

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def rating_mail_templates(settings, tmp_path):
    """Minimal rating mail templates listing the products the mail asks to review."""
    folder = tmp_path / "lfs" / "reviews"
    folder.mkdir(parents=True)
    (folder / "rating_mail.txt").write_text("Please review your products.")
    (folder / "rating_mail.html").write_text("{% for item in order_items %}{{ item.product_name }};{% endfor %}")
    settings.TEMPLATES = [{**settings.TEMPLATES[0], "DIRS": [str(tmp_path), *settings.TEMPLATES[0]["DIRS"]]}]


@pytest.fixture
def manager(client, admin_user, shop):
    """A test client logged in as a shop manager; the shop sends from and notifies fixed addresses.

    Other test folders leave a shop of their own behind, so this configures the shop the mails actually use."""
    shop = get_default_shop()
    shop.from_email = "shop@example.com"
    shop.notification_emails = "owner@example.com, office@example.com"
    shop.save()
    client.force_login(admin_user)
    return client


def order(email: str, state: int = CLOSED, closed_days_ago: int = 20, products=()) -> Order:
    """Create an order of the given state whose state changed the given number of days ago."""
    address = Address.objects.create()
    o = Order.objects.create(invoice_address=address, shipping_address=address, customer_email=email, state=state)
    Order.objects.filter(pk=o.pk).update(state_modified=timezone.now() - datetime.timedelta(days=closed_days_ago))
    for product in products:
        OrderItem.objects.create(order=o, product=product, product_amount=1)
    return o


def messages_of(response) -> list[str]:
    """Return the messages the request added for the manager."""
    return [str(m) for m in get_messages(response.wsgi_request)]


def rows_of(html: str) -> dict[str, str]:
    """Return the rows of the waiting list by the customer's e-mail address."""
    body = html.split("<tbody>")[-1].split("</tbody>")[0]  # the waiting list comes last
    return {re.search(r'href="mailto:([^"]+)"', row).group(1): row for row in re.split(r"<tr\b[^>]*>", body)[1:]}


def test_lists_the_closed_orders_without_a_rating_mail_with_the_time_they_become_due(manager):
    due = order("due@example.com")
    recent = order("recent@example.com", closed_days_ago=3)
    closed = timezone.localtime(recent.state_modified).replace(hour=15, minute=37, second=0, microsecond=0)
    Order.objects.filter(pk=recent.pk).update(state_modified=closed)
    order("open@example.com", state=SUBMITTED)
    order("old@example.com", closed_days_ago=61)  # older than the shop's maximum age: never mailed
    OrderRatingMail.objects.create(order=order("asked@example.com"))

    response = manager.get(reverse("lfs_manage_rating_mails"))

    assert list(response.context["page"].object_list) == [due, recent]  # the earliest due first
    rows = rows_of(response.content.decode())
    due_on = date_format(timezone.localtime(closed + datetime.timedelta(days=14)), "SHORT_DATETIME_FORMAT")
    assert re.search(rf"<td[^>]*>\s*{re.escape(due_on)}\s*</td>", rows["recent@example.com"])
    assert re.search(r">now<", rows["due@example.com"])
    assert "Send rating mails (1)" in response.content.decode()  # only the due order


def test_sends_exactly_the_orders_the_list_shows_as_due_now(manager):
    due = order("due@example.com")
    Order.objects.filter(pk=due.pk).update(customer_firstname="Jane", customer_lastname="Doe")
    other = order("other@example.com", closed_days_ago=30)
    order("recent@example.com", closed_days_ago=3)
    order("old@example.com", closed_days_ago=61)
    OrderRatingMail.objects.create(order=order("asked@example.com"))

    rows = rows_of(manager.get(reverse("lfs_manage_rating_mails")).content.decode())
    manager.post(reverse("lfs_send_rating_mails"))  # not a test run: the customers get the mails

    now = [email for email, row in rows.items() if re.search(r">now<", row)]
    assert now == ["other@example.com", "due@example.com"]
    assert sorted(now) == sorted(m.to[0] for m in mail.outbox)
    assert f'href="{reverse("lfs_manage_order", kwargs={"order_id": due.id})}"' in rows["due@example.com"]
    assert "Jane Doe" in rows["due@example.com"]
    assert str(other.id) in rows["other@example.com"]


def test_the_send_button_names_the_number_of_due_orders(manager):
    for i in range(3):
        order(f"due{i}@example.com")

    html = manager.get(reverse("lfs_manage_rating_mails")).content.decode()

    assert "Send rating mails (3)" in html
    assert "alert-info" not in html
    assert "disabled>" not in html.split('id="bcc-checkbox"')[1].split("</form>")[0]


def test_the_send_form_starts_without_test_and_without_a_copy_to_the_shop(manager):
    """Sending mails the customers and sends the shop no copies unless the manager switches them on."""
    order("due@example.com")

    html = manager.get(reverse("lfs_manage_rating_mails")).content.decode()

    switch = re.compile(r'<input[^>]*id="(test|bcc)-checkbox"[^>]*>')
    checked = {m.group(1): "checked" in m.group(0) for m in switch.finditer(html)}
    assert checked == {"test": False, "bcc": False}


def test_without_waiting_orders_it_says_so_and_the_send_button_is_disabled(manager):
    order("open@example.com", state=SUBMITTED)

    html = manager.get(reverse("lfs_manage_rating_mails")).content.decode()

    assert "No orders for rating mails" in html
    assert "disabled>" in html.split('id="bcc-checkbox"')[1].split("</form>")[0]


def test_orders_not_due_yet_are_listed_but_the_send_button_is_disabled(manager):
    order("recent@example.com", closed_days_ago=3)

    html = manager.get(reverse("lfs_manage_rating_mails")).content.decode()

    assert "recent@example.com" in rows_of(html)
    assert "Send rating mails (0)" in html
    assert "disabled>" in html.split('id="bcc-checkbox"')[1].split("</form>")[0]
    assert 'id="test-checkbox"' in html


def test_sends_each_due_customer_a_mail_and_marks_the_order(manager):
    first = order("first@example.com")
    second = order("second@example.com")

    response = manager.post(reverse("lfs_send_rating_mails"))

    assert sorted(m.to[0] for m in mail.outbox) == ["first@example.com", "second@example.com"]
    assert all(m.bcc == [] and m.from_email == "shop@example.com" for m in mail.outbox)
    assert set(OrderRatingMail.objects.values_list("order", flat=True)) == {first.pk, second.pk}
    assert messages_of(response) == ["Rating mails sent to 2 customers."]

    mail.outbox.clear()
    manager.post(reverse("lfs_send_rating_mails"))
    assert mail.outbox == []


def test_sending_redirects_so_a_refresh_sends_nothing_and_shows_the_result_once(manager):
    sent = order("first@example.com")

    response = manager.post(reverse("lfs_send_rating_mails"))

    assert response.status_code == 303
    assert response["Location"] == reverse("lfs_manage_rating_mails")
    assert len(mail.outbox) == 1
    shown = manager.get(response["Location"]).content.decode()
    assert "Rating mails sent to 1 customers." in shown
    assert f'href="{reverse("lfs_manage_order", kwargs={"order_id": sent.id})}"' in shown  # in the sent card
    again = manager.get(response["Location"]).content.decode()  # the refresh
    assert "Rating mails sent" not in again
    assert len(mail.outbox) == 1


def test_sending_with_htmx_answers_with_the_result_and_the_updated_list_in_place(manager):
    sent = order("sent@example.com")
    still_due = order("still-due@example.com")
    OrderRatingMail.objects.create(order=still_due)  # mailed meanwhile: neither sent nor listed
    order("waiting@example.com", closed_days_ago=3)  # not due yet

    response = manager.post(reverse("lfs_send_rating_mails"), HTTP_HX_REQUEST="true")

    assert response.status_code == 200
    html = response.content.decode()
    assert "<html" not in html
    assert "Rating mails sent to 1 customers." in html
    assert f'href="{reverse("lfs_manage_order", kwargs={"order_id": sent.id})}"' in html
    assert list(rows_of(html)) == ["waiting@example.com"]  # the list shows only the order not due yet
    assert 'hx-swap-oob="true"' in html and "Send rating mails (0)" in html
    assert messages_of(response) == []  # the result is in the answer, not left for the next page
    assert manager.get(reverse("lfs_manage_rating_mails")).content.decode().count("Rating mails sent") == 0


def test_bcc_sends_a_copy_to_the_shops_notification_addresses(manager):
    order("customer@example.com")

    manager.post(reverse("lfs_send_rating_mails"), {"bcc": "on"})

    assert mail.outbox[0].bcc == ["owner@example.com", "office@example.com"]


def test_a_test_run_mails_the_shop_and_marks_nothing(manager):
    order("customer@example.com")

    response = manager.post(reverse("lfs_send_rating_mails"), {"test": "on"})

    assert [m.to for m in mail.outbox] == [["owner@example.com", "office@example.com"]]
    assert not OrderRatingMail.objects.exists()
    assert messages_of(response) == ["Test mails sent to shop notification emails."]


def test_the_mail_asks_for_the_parent_of_a_bought_variant(manager):
    lamp = Product.objects.create(name="Lamp", slug="lamp", sub_type="1")
    red_lamp = Product.objects.create(name="Red lamp", slug="red-lamp", sub_type="2", parent=lamp)
    order("customer@example.com", products=[red_lamp])

    manager.post(reverse("lfs_send_rating_mails"))

    assert mail.outbox[0].alternatives[0][0] == "Lamp;"


def test_a_mail_that_cannot_be_sent_is_logged_and_the_order_stays_due(manager, settings, caplog):
    settings.EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
    settings.EMAIL_HOST, settings.EMAIL_PORT, settings.EMAIL_TIMEOUT = "127.0.0.1", 1, 2  # nothing listens there
    due = order("customer@example.com")

    with caplog.at_level(logging.ERROR, logger="lfs.manage.review_mails.services"):
        response = manager.post(reverse("lfs_send_rating_mails"))

    assert not OrderRatingMail.objects.exists()
    assert [(r.getMessage(), r.exc_info is not None) for r in caplog.records] == [
        (f"Rating mail for order {due.pk} could not be sent", True)
    ]
    assert messages_of(response) == ["Rating mails sent to 0 customers. 1 could not be sent and stay due."]
    assert list(manager.get(reverse("lfs_manage_rating_mails")).context["page"].object_list) == [due]


class RejectingBackend(EmailBackend):
    """Like the test outbox, but the mail server refuses every mail to an address starting with "rejected", as a
    provider does once its limit of outgoing mails is reached."""

    def send_messages(self, email_messages):
        for message in email_messages:
            if any(address.startswith("rejected") for address in message.recipients()):
                raise smtplib.SMTPDataError(554, b"5.7.0 limit on the number of allowed outgoing messages exceeded")
        return super().send_messages(email_messages)


@pytest.fixture
def rejecting_mail_server(settings):
    settings.EMAIL_BACKEND = f"{__name__}.RejectingBackend"


def test_rejected_mails_are_reported_as_a_warning_and_their_orders_stay_due(manager, rejecting_mail_server):
    sent = order("sent@example.com")
    rejected = [order("rejected-1@example.com"), order("rejected-2@example.com")]

    response = manager.post(reverse("lfs_send_rating_mails"))

    assert [(m.level, str(m)) for m in get_messages(response.wsgi_request)] == [
        (messages.WARNING, "Rating mails sent to 1 customers. 2 could not be sent and stay due.")
    ]
    assert list(OrderRatingMail.objects.values_list("order", flat=True)) == [sent.pk]
    assert set(manager.get(reverse("lfs_manage_rating_mails")).context["page"].object_list) == set(rejected)


def test_rejected_mails_are_reported_as_a_warning_in_place_with_htmx(manager, rejecting_mail_server):
    order("sent@example.com")
    order("rejected@example.com")

    response = manager.post(reverse("lfs_send_rating_mails"), HTTP_HX_REQUEST="true")

    html = response.content.decode()
    assert (
        '<p class="alert alert-warning">Rating mails sent to 1 customers. 1 could not be sent and stay due.</p>' in html
    )
    assert list(rows_of(html)) == ["rejected@example.com"]
    assert "Send rating mails (1)" in html


def test_a_test_run_whose_mails_are_rejected_says_so(manager, rejecting_mail_server):
    shop = get_default_shop()
    shop.notification_emails = "rejected@example.com"
    shop.save()
    order("customer@example.com")
    order("other@example.com")

    response = manager.post(reverse("lfs_send_rating_mails"), {"test": "on"})

    assert [(m.level, str(m)) for m in get_messages(response.wsgi_request)] == [
        (messages.WARNING, "Test mails sent to shop notification emails. 2 could not be sent.")
    ]
    assert mail.outbox == []


PAGE = reverse("lfs_manage_rating_mails")


def mailed(o: Order, days_ago: int) -> OrderRatingMail:
    """Record a rating mail sent to the order the given number of days ago."""
    m = OrderRatingMail.objects.create(order=o)
    OrderRatingMail.objects.filter(pk=m.pk).update(send_date=timezone.now() - datetime.timedelta(days=days_ago))
    m.refresh_from_db()
    return m


def review(email: str, days_ago: int) -> Review:
    lamp = Product.objects.create(name=f"Lamp {email}", slug=f"lamp-{email}")
    r = Review.objects.create(content=lamp, user_email=email, score=5)
    Review.objects.filter(pk=r.pk).update(creation_date=timezone.now() - datetime.timedelta(days=days_ago))
    return r


def test_the_waiting_list_shows_each_orders_total(manager):
    due = order("due@example.com")
    Order.objects.filter(pk=due.pk).update(price=1234.5)

    html = manager.get(PAGE).content.decode()

    assert re.search(r"<td[^>]*>[^<]*1[.,]234[.,]50", html)


def test_the_sent_tab_lists_the_sent_mails_newest_first_and_not_the_waiting_orders(manager):
    older = mailed(order("older@example.com"), days_ago=5)
    created = timezone.localtime(timezone.now() - datetime.timedelta(days=30)).replace(hour=9, minute=41)
    Order.objects.filter(pk=older.order_id).update(created=created)
    newer = mailed(order("newer@example.com"), days_ago=1)
    order("waiting@example.com")

    response = manager.get(PAGE, {"tab": "sent"})

    assert [m.pk for m in response.context["page"]] == [newer.pk, older.pk]
    html = response.content.decode()
    assert "waiting@example.com" not in html
    assert f'href="{reverse("lfs_manage_order", kwargs={"order_id": older.order_id})}"' in html
    assert date_format(created, "SHORT_DATETIME_FORMAT") in html  # the order date with its time
    assert "Send rating mails (1)" in html  # the button still counts the waiting orders


def test_the_sent_tab_links_the_review_the_customer_wrote_after_the_mail(manager):
    reviewed = mailed(order("Reviewed@Example.com"), days_ago=5)
    before = mailed(order("before@example.com"), days_ago=5)
    mailed(order("silent@example.com"), days_ago=5)
    mailed(order(""), days_ago=5)  # an order without an address
    written = review("reviewed@example.com", days_ago=2)  # the address in other case
    review("before@example.com", days_ago=9)  # written before the mail: not an answer to it
    review("", days_ago=1)  # anonymous reviews belong to nobody

    response = manager.get(PAGE, {"tab": "sent"})

    reviews = {m.order.customer_email: m.review_id for m in response.context["page"]}
    assert reviews == {
        "Reviewed@Example.com": written.pk,
        "before@example.com": None,
        "silent@example.com": None,
        "": None,
    }
    html = response.content.decode()
    assert html.count(reverse("lfs_manage_review", kwargs={"id": written.pk})) == 1
    del reviewed, before


def test_the_sent_tab_says_so_when_no_mail_was_sent(manager):
    order("waiting@example.com")

    html = manager.get(PAGE, {"tab": "sent"}).content.decode()

    assert "No rating mails have been sent yet" in html


def test_the_next_sent_mails_load_on_the_sent_tab(manager):
    for i in range(51):
        mailed(order(f"c{i}@example.com"), days_ago=1)

    html = manager.get(PAGE, {"tab": "sent"}).content.decode()
    url = re.search(r'data-load-more="next" href="([^"]*)"', html).group(1).replace("&amp;", "&")
    rows = manager.get(url, HTTP_HX_REQUEST="true")

    assert "tab=sent" in url
    assert len(rows.context["page"]) == 1 and isinstance(rows.context["page"][0], OrderRatingMail)


def test_the_list_sent_in_place_loads_its_next_orders_from_the_page_not_from_the_send_action(manager):
    for i in range(51):
        order(f"c{i}@example.com")

    html = manager.post(reverse("lfs_send_rating_mails"), {"test": "on"}, HTTP_HX_REQUEST="true").content.decode()

    url = re.search(r'data-load-more="next" href="([^"]*)"', html).group(1).replace("&amp;", "&")
    assert url.startswith(PAGE + "?")
    assert len(manager.get(url, HTTP_HX_REQUEST="true").context["page"]) == 1


def settings_card(html: str) -> str:
    """Return the text of the settings card in the aside, tags removed and spaces collapsed."""
    card = html.split('id="rating-mail-settings"')[1].split("</aside>")[0]
    return " ".join(re.sub(r"<[^>]+>", " ", card).split())


def test_the_page_shows_the_shops_rating_mail_settings_and_links_to_where_they_are_changed(manager):
    shop = get_default_shop()
    shop.rating_mail_delay, shop.rating_mail_max_age, shop.rating_mail_states = 21, 42, [CLOSED, SENT]
    shop.save()

    html = manager.get(reverse("lfs_manage_rating_mails")).content.decode()

    card = settings_card(html)
    assert "Delay 21 days after the change of state" in card
    assert "Maximum age 42 days" in card
    assert "Order states Sent, Closed" in card
    link = re.search(
        r'href="([^"]+)"[^>]*>\s*(?:<[^>]+>\s*)*Change settings', html.split('id="rating-mail-settings"')[1]
    )
    path, anchor = link.group(1).split("#")
    assert path == reverse("lfs_manage_shop_data")
    target = manager.get(path).content.decode().split(f'id="{anchor}"')[1]  # the section the link jumps to
    assert 'name="rating_mail_delay"' in target.split("lfs-form-section")[1]  # up to the next section


def test_the_settings_card_says_that_no_mails_are_sent_without_order_states(manager):
    shop = get_default_shop()
    shop.rating_mail_delay, shop.rating_mail_states = 1, []
    shop.save()

    card = settings_card(manager.get(reverse("lfs_manage_rating_mails")).content.decode())

    assert "Delay 1 day after the change of state" in card
    assert "Order states none, no mails are sent" in card


def test_the_waiting_list_shows_when_the_state_changed_the_due_time_counts_from(manager, settings):
    """An order is due a number of days after its last change of state, not after it was placed: the list shows that
    time beside the due time, so a manager sees why an older order is not due yet."""
    settings.LANGUAGE_CODE = "de"
    waiting = order("recent@example.com", closed_days_ago=3)
    changed = timezone.localtime(waiting.state_modified).replace(hour=14, minute=40, second=0, microsecond=0)
    Order.objects.filter(pk=waiting.pk).update(
        state_modified=changed, created=changed - datetime.timedelta(days=3, hours=5)
    )

    html = manager.get(reverse("lfs_manage_rating_mails")).content.decode()

    table = html.split("<thead>")[-1]  # the waiting list comes last
    headers = [re.sub(r"<[^>]+>|\s+", " ", th).strip() for th in re.findall(r"<th[^>]*>(.*?)</th>", table, re.S)]
    cells = [re.sub(r"<[^>]+>|\s+", " ", td).strip() for td in re.findall(r"<td[^>]*>(.*?)</td>", table, re.S)]
    row = dict(zip(headers, cells))
    assert row["Status geändert am"] == date_format(changed, "SHORT_DATETIME_FORMAT")
    due = timezone.localtime(changed.astimezone(datetime.UTC) + datetime.timedelta(days=14))  # 14 days, not 14 x 24 h
    assert row["Fällig am"] == date_format(due, "SHORT_DATETIME_FORMAT")
