"""Each shop manager chooses which dashboard tiles they see and in which order, tested through real requests: the
defaults without settings, the customize mode (a sidebar with a switch for every tile, the dashboard's tiles with
drag handles), switching tiles on and off, sorting, reset, refused keys, another user's settings and the permission.
Tiles the manager hides are not computed."""

import pytest
from django.contrib.auth.models import User
from django.urls import reverse

from lfs.catalog.models import Product
from lfs.manage.dashboard import services
from lfs.manage.dashboard.tiles import TILES
from lfs.manage.models import DashboardSettings

pytestmark = pytest.mark.django_db

DEFAULT_KEYS = [tile.key for tile in TILES if tile.default]
DEFAULT_STATUS = [
    "revenue-today",
    "revenue-month",
    "revenue-year",
    "average-order-value",
    "revenue-per-day",
    "revenue-per-month",
    "latest-orders",
    "top-products",
]


def shown(response) -> dict[str, list[str]]:
    """The keys of the tiles the dashboard shows, by section."""
    return {section["key"]: [item["tile"].key for item in section["tiles"]] for section in response.context["sections"]}


def stored(user: User) -> list[str]:
    return DashboardSettings.objects.get(user=user).tiles


def dashboard(client):
    return client.get(reverse("lfs_manage_dashboard"))


def switch_on(client, keys: list[str]):
    return client.post(reverse("lfs_manage_dashboard_customize"), {"tiles": keys})


def sort(client, keys: list[str]):
    return client.post(reverse("lfs_manage_dashboard_sort"), {"tiles": keys})


# The defaults


def test_without_settings_the_dashboard_shows_the_default_tiles_in_their_order(manager):
    sections = shown(dashboard(manager))

    assert sections == {
        "todo": ["open-orders", "reviews-to-moderate", "out-of-stock", "due-rating-mails"],
        "status": DEFAULT_STATUS,
    }
    assert not DashboardSettings.objects.exists()


def test_a_tile_that_is_off_by_default_is_not_shown(manager):
    assert "new-customers" not in sum(shown(dashboard(manager)).values(), [])


# The customize mode


def customize(client):
    return client.get(reverse("lfs_manage_dashboard_customize"))


def test_the_customize_mode_has_a_switch_for_every_tile_by_section(manager, admin_user):
    DashboardSettings.objects.create(user=admin_user, tiles=["top-products", "open-orders"])

    content = customize(manager).content.decode()

    sidebar = content.split('id="dashboard-sidebar"')[1]
    for tile in TILES:
        assert f'value="{tile.key}"' in sidebar
        assert str(tile.title) in sidebar
    todo, status = sidebar.split('data-switches="todo"')[1].split('data-switches="status"')
    assert 'value="open-orders"' in todo and 'value="open-orders"' not in status
    assert 'value="new-customers"' in status
    assert 'value="top-products" checked' in sidebar
    assert 'value="open-orders" checked' in sidebar
    assert sidebar.count(" checked") == 2


def test_the_customize_mode_shows_the_tiles_with_drag_handles(manager, admin_user):
    DashboardSettings.objects.create(user=admin_user, tiles=["top-products", "open-orders"])

    response = customize(manager)

    assert shown(response) == {"todo": ["open-orders"], "status": ["top-products"]}
    assert response.content.decode().count('class="bi bi-grip-vertical') == 2


def test_the_customize_mode_computes_only_the_shown_tiles(manager, admin_user, mocker):
    DashboardSettings.objects.create(user=admin_user, tiles=["top-products"])
    spies = [mocker.spy(services, name) for name in ("get_open_orders", "get_period_revenue", "get_top_products")]

    customize(manager)

    assert [spy.call_count for spy in spies] == [0, 0, 1]


def test_the_dashboard_has_neither_switches_nor_drag_handles(manager):
    content = dashboard(manager).content.decode()

    assert 'name="tiles"' not in content
    assert "bi-grip-vertical" not in content


# Switching tiles on and off


def test_switching_on_a_tile_adds_it_to_the_top_of_its_section(manager, admin_user):
    response = switch_on(manager, [*DEFAULT_KEYS, "new-customers"])

    assert stored(admin_user) == ["new-customers", *DEFAULT_KEYS]
    # The answer is the tiles of the customize mode, which can still be sorted.
    assert shown(response)["status"] == ["new-customers", *DEFAULT_STATUS]
    assert 'id="new-customers"' in response.content.decode()
    assert "bi-grip-vertical" in response.content.decode()
    assert shown(dashboard(manager))["status"] == ["new-customers", *DEFAULT_STATUS]


def test_switching_tiles_off_keeps_the_order_of_the_others(manager, admin_user):
    DashboardSettings.objects.create(user=admin_user, tiles=["top-products", "revenue-today", "open-orders"])

    # The posted order does not matter: the switches only say which tiles are on.
    switch_on(manager, ["open-orders", "revenue-today", "new-customers", "top-products"])
    assert stored(admin_user) == ["new-customers", "top-products", "revenue-today", "open-orders"]

    switch_on(manager, ["open-orders", "top-products"])
    assert stored(admin_user) == ["top-products", "open-orders"]


def test_switching_every_tile_off_leaves_the_sections_empty(manager, admin_user):
    response = switch_on(manager, [])

    assert stored(admin_user) == []
    assert shown(response) == {"todo": [], "status": []}
    content = response.content.decode()
    assert "To do" in content and "How it is going" in content


def test_switching_on_an_unknown_key_is_refused_and_keeps_the_settings(manager, admin_user):
    DashboardSettings.objects.create(user=admin_user, tiles=["open-orders"])

    response = switch_on(manager, ["revenue-today", "no-such-tile"])

    assert response.status_code == 400
    assert stored(admin_user) == ["open-orders"]


def test_unknown_stored_keys_are_ignored(manager, admin_user):
    DashboardSettings.objects.create(user=admin_user, tiles=["removed-tile", "revenue-year", "open-orders"])

    assert shown(dashboard(manager)) == {"todo": ["open-orders"], "status": ["revenue-year"]}


# Sorting


def test_sorting_stores_the_new_order_of_the_shown_tiles(manager, admin_user):
    Product.objects.create(name="Lamp", slug="lamp", manage_stock_amount=True, stock_amount=0)
    status = ["top-products", *DEFAULT_STATUS[:-1]]

    response = sort(manager, ["due-rating-mails", "open-orders", "out-of-stock", "reviews-to-moderate", *status])

    assert response.status_code == 204
    assert stored(admin_user) == ["due-rating-mails", "open-orders", "out-of-stock", "reviews-to-moderate", *status]
    assert shown(dashboard(manager))["status"] == status


def test_sorting_keeps_a_tile_in_its_place_that_the_page_did_not_show(manager, admin_user):
    # Out of stock is switched on but not shown (no product manages its stock), so the page does not post it.
    DashboardSettings.objects.create(user=admin_user, tiles=["open-orders", "out-of-stock", "due-rating-mails"])

    sort(manager, ["due-rating-mails", "open-orders"])

    assert stored(admin_user) == ["due-rating-mails", "out-of-stock", "open-orders"]


def test_sorting_does_not_switch_tiles_on(manager, admin_user):
    DashboardSettings.objects.create(user=admin_user, tiles=["open-orders", "revenue-today"])

    sort(manager, ["new-customers", "revenue-today", "open-orders"])

    assert stored(admin_user) == ["revenue-today", "open-orders"]


def test_sorting_an_unknown_key_is_refused(manager, admin_user):
    DashboardSettings.objects.create(user=admin_user, tiles=["open-orders", "revenue-today"])

    response = sort(manager, ["revenue-today", "no-such-tile", "open-orders"])

    assert response.status_code == 400
    assert stored(admin_user) == ["open-orders", "revenue-today"]


def test_sorting_needs_post(manager):
    assert manager.get(reverse("lfs_manage_dashboard_sort")).status_code == 405


# Reset, other users, permission


def test_reset_restores_the_defaults_and_stays_in_the_customize_mode(manager, admin_user):
    DashboardSettings.objects.create(user=admin_user, tiles=["revenue-year"])

    response = manager.post(reverse("lfs_manage_dashboard_reset"))

    assert not DashboardSettings.objects.filter(user=admin_user).exists()
    assert sum(shown(response).values(), []) == DEFAULT_KEYS
    sidebar = response.content.decode().split('id="dashboard-sidebar"')[1]
    assert sidebar.count(" checked") == len(DEFAULT_KEYS)


def test_reset_needs_post(manager):
    assert manager.get(reverse("lfs_manage_dashboard_reset")).status_code == 405


def test_changes_leave_another_users_settings_alone(manager, admin_user):
    other = User.objects.create_user("other", is_staff=True, is_superuser=True)
    DashboardSettings.objects.create(user=other, tiles=["top-products", "revenue-today"])

    switch_on(manager, ["open-orders", "revenue-today", "top-products"])
    sort(manager, ["top-products", "revenue-today", "open-orders"])
    manager.post(reverse("lfs_manage_dashboard_reset"))

    assert stored(other) == ["top-products", "revenue-today"]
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
            "get_new_customers",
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
        ("post", "lfs_manage_dashboard_sort"),
        ("post", "lfs_manage_dashboard_reset"),
    ],
)
def test_a_user_without_the_manage_permission_is_refused(client, shop, method, url_name):
    customer = User.objects.create_user("customer", password="secret")
    DashboardSettings.objects.create(user=customer, tiles=["open-orders", "revenue-today"])
    client.force_login(customer)

    response = getattr(client, method)(
        reverse(url_name), {"tiles": ["revenue-today", "open-orders"]} if method == "post" else {}
    )

    assert response.status_code == 302
    assert "login" in response["Location"]
    assert DashboardSettings.objects.get(user=customer).tiles == ["open-orders", "revenue-today"]
