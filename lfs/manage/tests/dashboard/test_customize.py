"""Each shop manager chooses which dashboard tiles they see and in which order, tested through real requests: the
defaults without settings, the edit mode, saving visibility and order, reset, refused keys, another user's settings
and the permission. Tiles the manager hides are not computed."""

import pytest
from django.contrib.auth.models import User
from django.urls import reverse

from lfs.manage.dashboard import services
from lfs.manage.dashboard.tiles import TILES
from lfs.manage.models import DashboardSettings

pytestmark = pytest.mark.django_db

DEFAULT_KEYS = [tile.key for tile in TILES if tile.default]


def shown(response) -> dict[str, list[str]]:
    """The keys of the tiles the dashboard shows, by section."""
    return {section["key"]: [item["tile"].key for item in section["tiles"]] for section in response.context["sections"]}


def dashboard(client):
    return client.get(reverse("lfs_manage_dashboard"))


def save(client, keys: list[str]):
    return client.post(reverse("lfs_manage_dashboard_customize"), {"tiles": keys})


def test_without_settings_the_dashboard_shows_the_default_tiles_in_their_order(manager):
    sections = shown(dashboard(manager))

    assert sections == {
        "todo": ["open-orders", "reviews-to-moderate", "out-of-stock", "due-rating-mails"],
        "status": [
            "revenue-today",
            "revenue-month",
            "revenue-year",
            "average-order-value",
            "revenue-per-day",
            "revenue-per-month",
            "latest-orders",
            "top-products",
        ],
    }
    assert not DashboardSettings.objects.exists()


def test_the_customize_mode_shows_every_tile_with_a_switch_and_a_handle(manager, admin_user):
    DashboardSettings.objects.create(user=admin_user, tiles=["top-products", "open-orders"])

    response = manager.get(reverse("lfs_manage_dashboard_customize"))

    # The tiles themselves, visible ones first in their order, hidden ones after them in their section.
    assert shown(response) == {
        "todo": ["open-orders", "reviews-to-moderate", "out-of-stock", "due-rating-mails"],
        "status": [
            "top-products",
            "revenue-today",
            "revenue-month",
            "revenue-year",
            "average-order-value",
            "revenue-per-day",
            "revenue-per-month",
            "latest-orders",
            "new-customers",
        ],
    }
    content = response.content.decode()
    for tile in TILES:
        assert f'id="{tile.key}"' in content
    assert content.count('class="bi bi-grip-vertical') == len(TILES)
    # Only the visible tiles are switched on.
    assert 'value="top-products" checked' in content
    assert 'value="open-orders" checked' in content
    assert 'value="revenue-today" checked' not in content
    assert content.count(" checked") == 2


def test_the_customize_mode_shows_a_tile_whose_condition_is_not_met(manager):
    # No product manages its stock, so the dashboard hides "Out of stock"; to switch it, it must be there.
    content = manager.get(reverse("lfs_manage_dashboard_customize")).content.decode()

    assert 'id="out-of-stock"' in content
    assert 'value="out-of-stock" checked' in content


def test_the_dashboard_itself_has_no_switches_or_handles(manager):
    content = dashboard(manager).content.decode()

    assert 'name="tiles"' not in content
    assert "bi-grip-vertical" not in content


def test_saving_stores_the_visible_tiles_in_their_order_and_shows_them(manager, admin_user):
    response = save(manager, ["top-products", "due-rating-mails", "revenue-today", "open-orders"])

    assert DashboardSettings.objects.get(user=admin_user).tiles == [
        "top-products",
        "due-rating-mails",
        "revenue-today",
        "open-orders",
    ]
    assert shown(response) == {"todo": ["due-rating-mails", "open-orders"], "status": ["top-products", "revenue-today"]}
    assert shown(dashboard(manager)) == shown(response)


def test_saving_twice_replaces_the_settings(manager, admin_user):
    save(manager, ["open-orders"])
    save(manager, ["latest-orders", "revenue-year"])

    assert DashboardSettings.objects.get(user=admin_user).tiles == ["latest-orders", "revenue-year"]


def test_hiding_every_tile_leaves_the_sections_empty(manager, admin_user):
    response = save(manager, [])

    assert DashboardSettings.objects.get(user=admin_user).tiles == []
    assert shown(response) == {"todo": [], "status": []}
    content = response.content.decode()
    assert "To do" in content and "How it is going" in content


def test_saving_an_unknown_key_is_refused_and_keeps_the_settings(manager, admin_user):
    DashboardSettings.objects.create(user=admin_user, tiles=["open-orders"])

    response = save(manager, ["revenue-today", "no-such-tile"])

    assert response.status_code == 400
    assert DashboardSettings.objects.get(user=admin_user).tiles == ["open-orders"]


def test_a_key_posted_twice_is_stored_once(manager, admin_user):
    save(manager, ["open-orders", "revenue-today", "open-orders"])

    assert DashboardSettings.objects.get(user=admin_user).tiles == ["open-orders", "revenue-today"]


def test_unknown_stored_keys_are_ignored(manager, admin_user):
    DashboardSettings.objects.create(user=admin_user, tiles=["removed-tile", "revenue-year", "open-orders"])

    assert shown(dashboard(manager)) == {"todo": ["open-orders"], "status": ["revenue-year"]}


def test_reset_restores_the_defaults(manager, admin_user):
    DashboardSettings.objects.create(user=admin_user, tiles=["revenue-year"])

    response = manager.post(reverse("lfs_manage_dashboard_reset"))

    assert not DashboardSettings.objects.filter(user=admin_user).exists()
    assert sum(shown(response).values(), []) == DEFAULT_KEYS


def test_saving_leaves_another_users_settings_alone(manager, admin_user):
    other = User.objects.create_user("other", is_staff=True, is_superuser=True)
    DashboardSettings.objects.create(user=other, tiles=["top-products"])

    save(manager, ["open-orders"])
    manager.post(reverse("lfs_manage_dashboard_reset"))

    assert DashboardSettings.objects.get(user=other).tiles == ["top-products"]
    assert not DashboardSettings.objects.filter(user=admin_user).exists()


def test_another_users_settings_do_not_change_my_dashboard(manager):
    other = User.objects.create_user("other", is_staff=True, is_superuser=True)
    DashboardSettings.objects.create(user=other, tiles=["top-products"])

    assert sum(shown(dashboard(manager)).values(), []) == DEFAULT_KEYS


def test_hidden_tiles_are_not_computed(manager, admin_user, mocker):
    DashboardSettings.objects.create(user=admin_user, tiles=["reviews-to-moderate"])
    computed = [
        mocker.spy(services, name)
        for name in (
            "get_open_orders",
            "get_products_out_of_stock",
            "get_due_rating_mails",
            "get_period_revenue",
            "get_average_order_value",
            "get_daily_revenue",
            "get_monthly_revenue",
            "get_latest_orders",
            "get_top_products",
        )
    ]
    reviews = mocker.spy(services, "get_reviews_to_moderate")

    dashboard(manager)

    assert reviews.call_count == 1
    assert [spy.call_count for spy in computed] == [0] * len(computed)


@pytest.mark.parametrize(
    "method, url_name",
    [
        ("get", "lfs_manage_dashboard_customize"),
        ("post", "lfs_manage_dashboard_customize"),
        ("post", "lfs_manage_dashboard_reset"),
    ],
)
def test_a_user_without_the_manage_permission_is_refused(client, shop, method, url_name):
    customer = User.objects.create_user("customer", password="secret")
    DashboardSettings.objects.create(user=customer, tiles=["open-orders"])
    client.force_login(customer)

    response = getattr(client, method)(reverse(url_name), {"tiles": ["revenue-today"]} if method == "post" else {})

    assert response.status_code == 302
    assert "login" in response["Location"]
    assert DashboardSettings.objects.get(user=customer).tiles == ["open-orders"]


def test_customizing_only_accepts_post_for_reset(manager):
    assert manager.get(reverse("lfs_manage_dashboard_reset")).status_code == 405
