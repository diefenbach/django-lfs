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

    assert "Notified" in html[html.index("<thead") : html.index("</thead>")]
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


APPLY = reverse("lfs_manage_apply_back_in_stock_filters")
RESET = reverse("lfs_manage_reset_back_in_stock_filters")


def listed(response) -> list[str]:
    return [s.email for s in response.context["page"]]


@pytest.fixture
def three_states() -> None:
    """One subscription in each state: waiting (confirmed), unconfirmed and notified."""
    lamp = Product.objects.create(name="Lamp", slug="lamp")
    vase = Product.objects.create(name="Vase", slug="vase")
    subscription(lamp, "waiting@example.com", days_ago=3, confirmed=True)
    subscription(vase, "unconfirmed@example.com", days_ago=2, confirmed=False)
    notified = subscription(vase, "notified@example.com", days_ago=1, confirmed=True)
    BackInStockSubscription.objects.filter(pk=notified.pk).update(notified=timezone.now())


@pytest.mark.parametrize(
    "status, emails",
    [
        ("waiting", ["waiting@example.com"]),
        ("unconfirmed", ["unconfirmed@example.com"]),
        ("notified", ["notified@example.com"]),
        ("", ["notified@example.com", "unconfirmed@example.com", "waiting@example.com"]),
    ],
)
def test_the_status_filter_lists_only_subscriptions_in_that_state(manager, three_states, status, emails):
    response = manager.post(APPLY, {"status": status}, follow=True)

    assert listed(response) == emails


def test_the_search_finds_the_product_name_and_the_address(manager, three_states):
    assert listed(manager.post(APPLY, {"search": "lAmP"}, follow=True)) == ["waiting@example.com"]
    assert listed(manager.post(APPLY, {"search": "unconfirmed@"}, follow=True)) == ["unconfirmed@example.com"]


def test_the_search_finds_a_variant_by_its_parents_name(manager):
    shirt = Product.objects.create(name="Shirt", slug="shirt", sub_type="1")
    red = Product.objects.create(name="", slug="shirt-red", parent=shirt, sub_type="2")
    subscription(red, "jane@example.com", days_ago=1, confirmed=True)
    subscription(Product.objects.create(name="Lamp", slug="lamp"), "john@example.com", days_ago=1, confirmed=True)

    assert listed(manager.post(APPLY, {"search": "shirt"}, follow=True)) == ["jane@example.com"]


def test_the_filter_stays_until_it_is_reset(manager, three_states):
    manager.post(APPLY, {"status": "waiting"})

    kept = manager.get(LIST)
    assert listed(kept) == ["waiting@example.com"]
    assert 'value="waiting" selected' in kept.content.decode()

    response = manager.get(RESET, follow=True)
    assert len(listed(response)) == 3


def test_says_so_when_nothing_matches_the_filter(manager, three_states):
    html = manager.post(APPLY, {"search": "nobody"}, follow=True).content.decode()

    assert "No notification matches the filter." in html
    assert "No customer waits for a product." not in html


def test_an_invalid_filter_keeps_the_previous_one(manager, three_states):
    manager.post(APPLY, {"status": "waiting"})

    response = manager.post(APPLY, {"status": "bogus", "search": "x" * 101}, follow=True)

    assert listed(response) == ["waiting@example.com"]


@pytest.mark.parametrize(
    "on, shown", [(True, "Products that are not deliverable show the form."), (False, "no mail goes out")]
)
def test_shows_whether_the_notifications_are_switched_on_and_links_the_setting(manager, shop, on, shown):
    shop.back_in_stock_notifications = on
    shop.save()

    html = manager.get(LIST).content.decode()

    assert shown in html
    assert f'href="{reverse("lfs_manage_shop_data")}"' in html


def test_users_without_the_manage_permission_cannot_filter(client, regular_user, shop):
    client.force_login(regular_user)

    assert client.post(APPLY, {"status": "waiting"}).status_code == 403
    assert client.get(RESET).status_code == 403
    assert "back-in-stock-filters" not in client.session
