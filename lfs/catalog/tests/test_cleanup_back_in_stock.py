"""The command cleanup_back_in_stock deletes back-in-stock notifications that were never confirmed within a week;
confirmed ones wait for their product however old they are. The creation times are set relative to the current
moment, so the tests pass at any time of day."""

import datetime
import io

import pytest
from django.core.management import call_command
from django.utils import timezone

from lfs.catalog.models import BackInStockSubscription, Product

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("shop")]


def subscription(email: str, age: datetime.timedelta, confirmed: bool) -> BackInStockSubscription:
    product, _ = Product.objects.get_or_create(name="Lamp", slug="lamp")
    s = BackInStockSubscription.objects.create(
        product=product, email=email, confirmed=timezone.now() - age if confirmed else None
    )
    BackInStockSubscription.objects.filter(pk=s.pk).update(created=timezone.now() - age)
    return s


@pytest.mark.parametrize("command", ["cleanup_back_in_stock", "lfs_cleanup"])
def test_deletes_unconfirmed_notifications_older_than_7_days_only(command):
    subscription("stale@example.com", datetime.timedelta(days=7, minutes=1), confirmed=False)
    subscription("fresh@example.com", datetime.timedelta(days=6, hours=23), confirmed=False)
    subscription("confirmed@example.com", datetime.timedelta(days=60), confirmed=True)

    call_command(command, stdout=io.StringIO())

    assert sorted(BackInStockSubscription.objects.values_list("email", flat=True)) == [
        "confirmed@example.com",
        "fresh@example.com",
    ]


def test_reports_how_many_it_deleted():
    subscription("stale@example.com", datetime.timedelta(days=8), confirmed=False)
    out = io.StringIO()

    call_command("cleanup_back_in_stock", stdout=out)

    assert out.getvalue() == "Removed 1 unconfirmed back-in-stock notifications\n"
