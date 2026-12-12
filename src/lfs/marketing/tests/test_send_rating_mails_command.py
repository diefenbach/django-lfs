"""The command lfs_send_rating_mails, which a daily cron job runs: it sends the due rating mails as the button on the
management's rating mails page does, without a copy to the shop unless --bcc is given, and with --dry-run only says
how many are due."""

import datetime

import pytest
from django.core import mail
from django.core.management import call_command
from django.utils import timezone

from lfs.addresses.models import Address
from lfs.core.utils import get_default_shop
from lfs.marketing.models import OrderRatingMail
from lfs.order.models import Order
from lfs.order.settings import CLOSED

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def configured_shop(shop, settings, tmp_path):
    """The shop sends from and notifies fixed addresses; minimal mail templates."""
    folder = tmp_path / "lfs" / "reviews"
    folder.mkdir(parents=True)
    (folder / "rating_mail.txt").write_text("Please review your products.")
    (folder / "rating_mail.html").write_text("<p>Please review your products.</p>")
    settings.TEMPLATES = [{**settings.TEMPLATES[0], "DIRS": [str(tmp_path), *settings.TEMPLATES[0]["DIRS"]]}]
    shop = get_default_shop()
    shop.from_email = "shop@example.com"
    shop.notification_emails = "owner@example.com"
    shop.save()


def closed(email: str, days_ago: int) -> Order:
    address = Address.objects.create()
    o = Order.objects.create(invoice_address=address, shipping_address=address, customer_email=email, state=CLOSED)
    Order.objects.filter(pk=o.pk).update(state_modified=timezone.now() - datetime.timedelta(days=days_ago))
    return o


def run(*args: str) -> str:
    from io import StringIO

    out = StringIO()
    call_command("lfs_send_rating_mails", *args, stdout=out)
    return out.getvalue()


def test_sends_the_due_mails_without_a_copy_to_the_shop_and_marks_the_orders():
    due = closed("due@example.com", days_ago=20)
    closed("soon@example.com", days_ago=3)
    closed("old@example.com", days_ago=61)

    out = run()

    assert [(m.to, m.bcc) for m in mail.outbox] == [(["due@example.com"], [])]
    assert list(OrderRatingMail.objects.values_list("order_id", flat=True)) == [due.pk]
    assert "Sent 1 rating mails" in out


def test_with_bcc_sends_a_copy_to_the_shops_notification_addresses():
    closed("due@example.com", days_ago=20)

    run("--bcc")

    assert [(m.to, m.bcc) for m in mail.outbox] == [(["due@example.com"], ["owner@example.com"])]


def test_a_second_run_sends_nothing_again():
    closed("due@example.com", days_ago=20)
    run()

    out = run()

    assert len(mail.outbox) == 1
    assert "Sent 0 rating mails" in out


def test_a_dry_run_only_counts_the_due_mails():
    closed("due@example.com", days_ago=20)
    closed("other@example.com", days_ago=30)

    out = run("--dry-run")

    assert "2 rating mails are due" in out
    assert mail.outbox == [] and not OrderRatingMail.objects.exists()


def test_a_failed_mail_is_reported_and_the_order_stays_due(settings):
    closed("due@example.com", days_ago=20)
    settings.EMAIL_BACKEND = "lfs.marketing.tests.test_send_rating_mails_command.FailingBackend"

    out = run()

    assert "Sent 0 rating mails, 1 failed" in out
    assert not OrderRatingMail.objects.exists()


class FailingBackend:
    """A mail backend whose every mail fails."""

    def __init__(self, *args, **kwargs):
        pass

    def send_messages(self, messages):
        raise OSError("connection refused")
