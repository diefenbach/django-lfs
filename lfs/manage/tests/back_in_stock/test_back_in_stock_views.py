"""The list of back-in-stock notifications in the management, tested through real requests: what it shows of each
subscription, deleting one through the confirmation modal, and that only shop managers get there. Loading further
rows on scroll is tested with the other lists in lfs/manage/tests/test_load_on_scroll.py."""

import datetime

import pytest
from django.contrib.messages import get_messages
from django.urls import reverse
from django.utils.formats import date_format
from django.utils import timezone

from lfs.catalog.models import BackInStockSubscription, Product

pytestmark = pytest.mark.django_db

LIST = reverse("lfs_manage_back_in_stock")


def subscription(product: Product, email: str, days_ago: int, confirmed: bool) -> BackInStockSubscription:
    created = timezone.now() - datetime.timedelta(days=days_ago)
    s = BackInStockSubscription.objects.create(product=product, email=email, confirmed=created if confirmed else None)
    BackInStockSubscription.objects.filter(pk=s.pk).update(created=created)
    return s


def test_lists_every_subscription_newest_first_with_product_address_and_confirmation(manager):
    lamp = Product.objects.create(name="Lamp", slug="lamp")
    vase = Product.objects.create(name="Vase", slug="vase")
    old = subscription(lamp, "old@example.com", days_ago=5, confirmed=True)
    new = subscription(vase, "new@example.com", days_ago=1, confirmed=False)

    response = manager.get(LIST)

    assert [s.pk for s in response.context["page"]] == [new.pk, old.pk]
    html = response.content.decode()
    assert html.index("new@example.com") < html.index("old@example.com")
    assert f'href="{reverse("lfs_manage_product_data", kwargs={"id": lamp.id})}"' in html
    assert "Not confirmed" in html
    assert '<a href="mailto:new@example.com">new@example.com</a>' in html
    assert reverse("lfs_manage_delete_back_in_stock_confirm", kwargs={"pk": old.pk}) in html


def test_shows_when_a_subscription_was_notified(manager):
    lamp = Product.objects.create(name="Lamp", slug="lamp")
    notified_at = datetime.datetime(2026, 3, 2, 14, 5, tzinfo=datetime.UTC)
    notified = subscription(lamp, "notified@example.com", days_ago=3, confirmed=True)
    BackInStockSubscription.objects.filter(pk=notified.pk).update(notified=notified_at)
    subscription(lamp, "waiting@example.com", days_ago=2, confirmed=True)

    html = manager.get(LIST).content.decode()

    assert "<th>Notified</th>" in html
    rows = {row.split("mailto:")[1].split('"')[0]: row for row in html.split("<tr>")[2:]}
    shown = date_format(timezone.localtime(notified_at), "SHORT_DATETIME_FORMAT")
    assert shown in rows["notified@example.com"]
    assert shown not in rows["waiting@example.com"]


def test_says_so_when_nobody_waits(manager):
    html = manager.get(LIST).content.decode()

    assert "No customer waits for a product." in html


def test_the_confirmation_names_the_address_and_the_product(manager):
    lamp = Product.objects.create(name="Lamp", slug="lamp")
    s = subscription(lamp, "jane@example.com", days_ago=1, confirmed=True)

    html = manager.get(reverse("lfs_manage_delete_back_in_stock_confirm", kwargs={"pk": s.pk})).content.decode()

    assert "jane@example.com" in html and "Lamp" in html
    assert f'action="{reverse("lfs_manage_delete_back_in_stock", kwargs={"pk": s.pk})}"' in html


def test_deletes_the_subscription_and_shows_the_list(manager):
    lamp = Product.objects.create(name="Lamp", slug="lamp")
    gone = subscription(lamp, "jane@example.com", days_ago=1, confirmed=True)
    kept = subscription(lamp, "john@example.com", days_ago=1, confirmed=True)

    response = manager.post(reverse("lfs_manage_delete_back_in_stock", kwargs={"pk": gone.pk}))

    assert response["Location"] == LIST
    assert list(BackInStockSubscription.objects.all()) == [kept]
    assert [str(m) for m in get_messages(response.wsgi_request)] == ["The notification has been deleted."]


def test_an_unknown_subscription_is_not_found(manager):
    assert manager.get(reverse("lfs_manage_delete_back_in_stock_confirm", kwargs={"pk": 999})).status_code == 404
    assert manager.post(reverse("lfs_manage_delete_back_in_stock", kwargs={"pk": 999})).status_code == 404


def test_users_without_the_manage_permission_see_and_delete_nothing(client, regular_user, shop):
    lamp = Product.objects.create(name="Lamp", slug="lamp")
    s = subscription(lamp, "jane@example.com", days_ago=1, confirmed=True)
    client.force_login(regular_user)

    responses = [
        client.get(LIST),
        client.get(reverse("lfs_manage_delete_back_in_stock_confirm", kwargs={"pk": s.pk})),
        client.post(reverse("lfs_manage_delete_back_in_stock", kwargs={"pk": s.pk})),
    ]

    assert [r.status_code for r in responses] == [403, 403, 403]
    assert all("jane@example.com" not in r.content.decode() for r in responses)
    assert BackInStockSubscription.objects.filter(pk=s.pk).exists()
