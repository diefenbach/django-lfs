"""Each shop manager lays out their dashboard on a grid of 4 columns, tested through real requests: the default
layout without settings, the customize mode (a sidebar with a switch for every tile, the tiles draggable anywhere and
the free cells to drop them on), switching tiles on and off, moving tiles to any cell (free cells stay free, nothing
moves up), choosing the width of a tile, reset, refused input, another user's settings and the permission. Tiles the manager hides are not
computed."""

import pytest
from django.contrib.auth.models import User
from django.urls import reverse

from lfs.catalog import stock
from lfs.manage.dashboard import services
from lfs.manage.dashboard.tiles import TILES, switch_tiles
from lfs.manage.models import DashboardSettings
from lfs.order import figures

pytestmark = pytest.mark.django_db

DEFAULT_KEYS = [tile.key for tile in TILES if tile.default]
# The daily work at the top, the revenue below. Number tiles take one cell; the greeting, the latest orders, the open
# orders, the products out of stock, the quick links and the charts two rows, the latest orders, the products out of
# stock and the charts also two columns, the products customers wait for the whole last row. The rows are full, so no
# tile is stretched and no cell stays free.
DEFAULT_LAYOUT = {
    "greeting": (0, 0),
    "latest-orders": (0, 1),
    "open-orders": (0, 3),
    "reviews-to-moderate": (2, 0),
    "out-of-stock": (2, 1),
    "due-rating-mails": (2, 3),
    "quick-links": (3, 0),
    "revenue-today": (3, 3),
    "revenue-month": (4, 1),
    "revenue-year": (4, 2),
    "average-order-value": (4, 3),
    "revenue-per-day": (5, 0),  # the two charts side by side in the sixth and seventh row
    "revenue-per-month": (5, 2),
    "back-in-stock": (7, 0),  # four columns wide in the eighth row
}
TWO_ROWS = {
    "greeting",
    "open-orders",
    "out-of-stock",
    "quick-links",
    "revenue-per-day",
    "revenue-per-month",
    "latest-orders",
}
# The default layout without the quick links, so the first cells of the fourth and fifth row are free.
WITH_A_FREE_CELL = {key: cell for key, cell in DEFAULT_LAYOUT.items() if key != "quick-links"}


def layout(response) -> dict[str, tuple[int, int]]:
    """Where the dashboard shows its tiles: the row and column of each tile's first cell."""
    return {item["tile"].key: (item["row"], item["col"]) for item in response.context["tiles"]}


def sizes(response) -> dict[str, tuple[int, int]]:
    """The width and height of each tile the dashboard shows."""
    return {item["tile"].key: (item["width"], item["height"]) for item in response.context["tiles"]}


def place(key: str, row: int, col: int, height: int = 1) -> dict[str, object]:
    """A stored entry of a tile, by default one row high."""
    return {"key": key, "row": row, "col": col, "height": height}


def old_place(key: str, row: int, col: int, width: int = 1) -> dict[str, object]:
    """A stored entry from before tiles had a height."""
    return {"key": key, "row": row, "col": col, "width": width}


def stored_layout(user: User) -> dict[str, tuple[int, int]]:
    return {entry["key"]: (entry["row"], entry["col"]) for entry in DashboardSettings.objects.get(user=user).tiles}


def stored_widths(user: User) -> dict[str, int]:
    return {entry["key"]: entry["width"] for entry in DashboardSettings.objects.get(user=user).tiles}


def stored_heights(user: User) -> dict[str, int]:
    return {entry["key"]: entry["height"] for entry in DashboardSettings.objects.get(user=user).tiles}


def dashboard(client):
    return client.get(reverse("lfs_manage_dashboard"))


def customize(client):
    return client.get(reverse("lfs_manage_dashboard_customize"))


def switch_on(client, keys: list[str]):
    return client.post(reverse("lfs_manage_dashboard_customize"), {"tiles": keys})


def resize(client, key: str, col: object, width: object, height: object = 1, row: object = None):
    """Resizes the tile ``key``; with ``row`` its top row moves there (the top edge), else it stays."""
    data = {"tile": key, "col": col, "width": width, "height": height}
    if row is not None:
        data["row"] = row
    return client.post(reverse("lfs_manage_dashboard_resize"), data)


def move(client, key: str, row: object, col: object):
    return client.post(reverse("lfs_manage_dashboard_move"), {"tile": key, "row": row, "col": col})


# The default layout


def test_without_settings_the_dashboard_shows_the_default_layout(manager):
    assert layout(dashboard(manager)) == DEFAULT_LAYOUT
    assert not DashboardSettings.objects.exists()


def test_the_default_layout_gives_lists_and_charts_two_rows_and_leaves_no_cell_free(manager):
    response = dashboard(manager)

    assert {key for key, (_, height) in sizes(response).items() if height == 2} == TWO_ROWS
    assert {height for _, height in sizes(response).values()} == {1, 2}
    taken = [
        (row + down, col + across)
        for item in response.context["tiles"]
        for row, col in [(item["row"], item["col"])]
        for down in range(item["height"])
        for across in range(item["width"])
    ]
    assert sorted(taken) == [(row, col) for row in range(8) for col in range(4)]  # no gaps, no overlaps


def test_a_tile_that_is_off_by_default_is_not_shown(manager):
    shown = layout(dashboard(manager))

    assert "top-products" not in shown
    assert "new-customers" not in shown


def test_each_tile_stands_in_its_cell(manager, admin_user):
    DashboardSettings.objects.create(user=admin_user, tiles=[place("top-products", 4, 0)])

    content = dashboard(manager).content.decode()

    assert (
        'data-key="top-products" data-row="4" data-col="0" style="--row: 5; --col: 1; --span: 2; --rowspan: 1;"'
        in content
    )


# The customize mode


def test_the_customize_mode_has_a_switch_for_every_tile(manager, admin_user):
    DashboardSettings.objects.create(user=admin_user, tiles=[place("top-products", 0, 0), place("open-orders", 1, 3)])

    content = customize(manager).content.decode()

    sidebar = content.split('id="dashboard-sidebar"')[1]
    for tile in TILES:
        assert f'value="{tile.key}"' in sidebar
        assert str(tile.title) in sidebar
    assert 'value="top-products" checked' in sidebar
    assert 'value="open-orders" checked' in sidebar
    assert sidebar.count(" checked") == 2


def test_the_customize_mode_makes_the_tiles_draggable_and_shows_the_free_cells(manager, admin_user):
    DashboardSettings.objects.create(user=admin_user, tiles=[place("top-products", 0, 0), place("open-orders", 1, 3)])

    response = customize(manager)

    assert layout(response) == {"top-products": (0, 0), "open-orders": (1, 3)}
    content = response.content.decode()
    assert content.count('draggable="true"') == 2
    assert 'data-key="top-products" draggable="true"' in content
    assert "bi-grip-vertical" not in content  # the whole tile is the handle
    assert "{#" not in content  # no template comment leaks into the page
    # Top products (two columns) stands at the left border and can shrink there; Open orders (one column) stands at
    # the right one and can neither grow over it nor shrink, so it has no edge there.
    assert (content.count('data-edge="start"'), content.count('data-edge="end"')) == (2, 1)
    # Every free cell of the used rows and of one more row below, to drop a tile on.
    free = {(0, 2), (0, 3), (1, 0), (1, 1), (1, 2), (2, 0), (2, 1), (2, 2), (2, 3)}
    assert content.count("dashboard-free-cell") == len(free)
    for row, col in free:
        assert f'dashboard-free-cell" data-row="{row}" data-col="{col}"' in content


def test_the_customize_mode_computes_only_the_shown_tiles(manager, admin_user, mocker):
    DashboardSettings.objects.create(user=admin_user, tiles=[place("top-products", 0, 0)])
    spies = [
        mocker.spy(module, name)
        for module, name in (
            (services, "get_open_orders"),
            (figures, "get_period_revenue"),
            (figures, "get_top_products"),
        )
    ]

    customize(manager)

    assert [spy.call_count for spy in spies] == [0, 0, 1]


def test_the_dashboard_has_neither_switches_nor_draggable_tiles_nor_free_cells(manager):
    content = dashboard(manager).content.decode()

    assert 'name="tiles"' not in content
    assert "draggable" not in content
    assert "dashboard-resize" not in content
    assert "dashboard-free-cell" not in content


# Switching tiles on and off


def test_switching_on_puts_a_tile_into_the_first_free_cell_it_fits(manager, admin_user):
    DashboardSettings.objects.create(
        user=admin_user, tiles=[place("open-orders", 0, 0), place("revenue-per-day", 0, 2)]
    )

    response = switch_on(manager, ["open-orders", "revenue-per-day", "top-products", "reviews-to-moderate"])

    # In the order of TILES: Reviews to moderate fills the gap in row 0; Top products (two cells wide) needs a new row.
    expected = {
        "open-orders": (0, 0),
        "reviews-to-moderate": (0, 1),
        "revenue-per-day": (0, 2),
        "top-products": (1, 0),
    }
    assert stored_layout(admin_user) == expected
    assert layout(response) == expected
    assert 'draggable="true"' in response.content.decode()  # still the customize mode


def test_switching_a_tile_off_leaves_its_cell_free(manager, admin_user):
    switch_on(manager, [key for key in DEFAULT_KEYS if key != "revenue-today"])

    expected = {key: cell for key, cell in DEFAULT_LAYOUT.items() if key != "revenue-today"}
    assert stored_layout(admin_user) == expected
    assert layout(dashboard(manager)) == expected


def test_switching_every_tile_off_leaves_the_dashboard_empty(manager, admin_user):
    response = switch_on(manager, [])

    assert DashboardSettings.objects.get(user=admin_user).tiles == []
    assert layout(response) == {}
    assert "No tiles are shown." in response.content.decode()


def test_switching_on_an_unknown_key_is_refused_and_keeps_the_settings(manager, admin_user):
    DashboardSettings.objects.create(user=admin_user, tiles=[place("open-orders", 0, 0)])

    response = switch_on(manager, ["revenue-today", "no-such-tile"])

    assert response.status_code == 400
    assert stored_layout(admin_user) == {"open-orders": (0, 0)}


def test_invalid_stored_entries_are_ignored(manager, admin_user):
    DashboardSettings.objects.create(
        user=admin_user,
        tiles=[
            place("removed-tile", 0, 0),
            place("revenue-year", 2, 1),
            "open-orders",
            place("open-orders", "x", 0),
            place("top-products", 2, 3),  # two cells wide: does not fit into the last column
            place("due-rating-mails", 2, 1),  # the cell is taken
            place("reviews-to-moderate", -1, 0),
            {**place("revenue-today", 3, 0), "width": "2"},
            {**place("revenue-month", 3, 0), "width": True},
            {**place("revenue-today", 3, 1), "width": 4},  # reaches out of the grid
        ],
    )

    assert layout(dashboard(manager)) == {"revenue-year": (2, 1)}


# Moving tiles


def test_moving_a_tile_to_a_free_cell_leaves_its_old_cells_free(manager, admin_user):
    response = move(manager, "latest-orders", 8, 0)

    expected = {**DEFAULT_LAYOUT, "latest-orders": (8, 0)}
    assert stored_layout(admin_user) == expected
    assert layout(response) == expected
    assert layout(dashboard(manager)) == expected
    assert 'dashboard-free-cell" data-row="1" data-col="2"' in response.content.decode()


def test_moving_a_tile_onto_another_one_swaps_them(manager, admin_user):
    move(manager, "revenue-today", 4, 1)

    assert stored_layout(admin_user) == {**DEFAULT_LAYOUT, "revenue-today": (4, 1), "revenue-month": (3, 3)}


def test_a_wide_tile_dropped_on_the_last_column_stays_inside_the_grid(manager, admin_user):
    move(manager, "latest-orders", 8, 3)

    assert stored_layout(admin_user)["latest-orders"] == (8, 2)


def test_a_wide_tile_dropped_on_a_small_one_swaps_place_and_size_with_it(manager, admin_user):
    response = move(manager, "revenue-per-day", 4, 1)

    expected = {**DEFAULT_LAYOUT, "revenue-per-day": (4, 1), "revenue-month": (5, 0)}
    assert stored_layout(admin_user) == expected
    assert layout(response) == expected
    assert (sizes(response)["revenue-per-day"], sizes(response)["revenue-month"]) == ((1, 1), (2, 2))


def test_a_small_tile_dropped_on_another_cell_of_a_large_one_swaps_place_and_size_with_it(manager, admin_user):
    move(manager, "revenue-today", 6, 1)  # the second row and column of Revenue per day

    assert stored_layout(admin_user) == {**DEFAULT_LAYOUT, "revenue-today": (5, 0), "revenue-per-day": (3, 3)}
    widths, heights = stored_widths(admin_user), stored_heights(admin_user)
    assert (widths["revenue-today"], heights["revenue-today"]) == (2, 2)
    assert (widths["revenue-per-day"], heights["revenue-per-day"]) == (1, 1)


def test_a_wide_tile_dropped_on_a_wide_one_swaps_with_it(manager, admin_user):
    move(manager, "latest-orders", 5, 2)

    assert stored_layout(admin_user) == {**DEFAULT_LAYOUT, "latest-orders": (5, 2), "revenue-per-month": (0, 1)}


def test_a_wide_tile_dropped_on_a_free_cell_pushes_the_tile_next_to_it_into_its_old_place(manager, admin_user):
    DashboardSettings.objects.create(
        user=admin_user, tiles=[place("open-orders", 0, 1), {**place("revenue-per-day", 1, 0), "width": 2}]
    )

    move(manager, "revenue-per-day", 0, 0)

    assert stored_layout(admin_user) == {"revenue-per-day": (0, 0), "open-orders": (1, 0)}
    assert stored_widths(admin_user)["revenue-per-day"] == 2


@pytest.mark.parametrize(
    "key, row, col",
    [
        ("no-such-tile", 4, 0),
        ("top-products", 6, 0),  # more than one row below the last one
        ("top-products", -1, 0),
        ("top-products", 4, 4),
        ("top-products", "x", 0),
    ],
)
def test_an_invalid_move_is_refused(manager, admin_user, key, row, col):
    response = move(manager, key, row, col)

    assert response.status_code == 400
    assert not DashboardSettings.objects.filter(user=admin_user).exists()


def test_a_tile_that_is_not_shown_can_be_neither_moved_nor_resized(manager, admin_user):
    DashboardSettings.objects.create(user=admin_user, tiles=[place("open-orders", 0, 0)])

    assert move(manager, "top-products", 1, 0).status_code == 400
    assert resize(manager, "top-products", 0, 2).status_code == 400
    assert stored_layout(admin_user) == {"open-orders": (0, 0)}


def test_moving_needs_post(manager):
    assert manager.get(reverse("lfs_manage_dashboard_move")).status_code == 405


# Choosing the width of a tile


def test_the_customize_mode_gives_the_tiles_edges_to_resize_them(manager, admin_user):
    DashboardSettings.objects.create(user=admin_user, tiles=[place("top-products", 0, 1)])

    content = customize(manager).content.decode()

    assert f'data-resize-url="{reverse("lfs_manage_dashboard_resize")}"' in content
    assert 'data-max-height="3"' in content
    assert (content.count('data-edge="start"'), content.count('data-edge="end"')) == (1, 1)


@pytest.mark.parametrize(
    "col, width, edges",
    [
        (0, 1, (0, 1)),  # can neither grow over the left border nor shrink
        (3, 1, (1, 0)),  # can neither grow over the right border nor shrink
        (0, 3, (1, 1)),  # shrinks by its left edge
        (1, 3, (1, 1)),  # shrinks by its right edge
        (0, 4, (1, 1)),  # as wide as the grid: shrinks by either edge
    ],
)
def test_a_tile_at_the_border_of_the_grid_has_an_edge_there_only_when_it_can_shrink(
    manager, admin_user, col, width, edges
):
    DashboardSettings.objects.create(user=admin_user, tiles=[{**place("top-products", 0, col), "width": width}])

    content = customize(manager).content.decode()

    assert (content.count('data-edge="start"'), content.count('data-edge="end"')) == edges


def test_a_narrowed_tile_frees_the_cells_it_no_longer_takes(manager, admin_user):
    response = resize(manager, "latest-orders", 1, 1, 2)

    assert stored_layout(admin_user) == DEFAULT_LAYOUT
    assert stored_widths(admin_user)["latest-orders"] == 1
    content = response.content.decode()
    assert (
        'data-key="latest-orders" draggable="true" data-row="0" data-col="1"'
        ' style="--row: 1; --col: 2; --span: 1; --rowspan: 2;"'
    ) in content
    assert 'dashboard-free-cell" data-row="0" data-col="2"' in content
    assert 'dashboard-free-cell" data-row="1" data-col="2"' in content


def test_a_widened_tile_takes_the_free_cells_to_its_right(manager, admin_user):
    DashboardSettings.objects.create(user=admin_user, tiles=[place("open-orders", 0, 0)])

    resize(manager, "open-orders", 0, 3)

    assert stored_layout(admin_user) == {"open-orders": (0, 0)}
    assert stored_widths(admin_user) == {"open-orders": 3}
    assert 'data-key="open-orders" data-row="0" data-col="0" style="--row: 1; --col: 1; --span: 3; --rowspan: 1;"' in (
        dashboard(manager).content.decode()
    )


def test_a_widened_tile_pushes_the_tiles_in_its_way_down_to_the_next_free_cells(manager, admin_user):
    switch_tiles(admin_user, WITH_A_FREE_CELL)
    resize(manager, "greeting", 0, 3, 2)

    # The latest orders (two columns, two rows) lose all their cells and do not fit into the free cells of the
    # first column, so they move on into new rows at the bottom; the open orders at the right edge stay.
    expected = {**WITH_A_FREE_CELL, "latest-orders": (8, 0)}
    assert stored_layout(admin_user) == expected
    assert stored_widths(admin_user)["greeting"] == 3
    assert stored_widths(admin_user)["latest-orders"] == 2


def test_a_pushed_tile_moves_on_and_not_back_into_a_gap_above(manager, admin_user):
    DashboardSettings.objects.create(user=admin_user, tiles=[place("open-orders", 1, 0), place("revenue-today", 1, 1)])

    resize(manager, "open-orders", 0, 2)

    assert stored_layout(admin_user) == {"open-orders": (1, 0), "revenue-today": (1, 2)}


def test_a_widened_tile_makes_its_neighbour_narrower(manager, admin_user):
    resize(manager, "revenue-per-day", 0, 3, 2)

    # Revenue per month gives up the cells it loses and keeps its right edge and its height.
    assert stored_layout(admin_user) == {**DEFAULT_LAYOUT, "revenue-per-month": (5, 3)}
    assert stored_heights(admin_user)["revenue-per-month"] == 2
    widths = stored_widths(admin_user)
    assert (widths["revenue-per-day"], widths["revenue-per-month"]) == (3, 1)


def test_a_neighbour_without_cells_left_moves_on_with_its_width(manager, admin_user):
    resize(manager, "revenue-per-day", 0, 4, 2)

    assert stored_layout(admin_user) == {**DEFAULT_LAYOUT, "revenue-per-month": (8, 0)}
    assert stored_widths(admin_user)["revenue-per-month"] == 2


def test_a_tile_growing_to_the_left_makes_its_neighbour_there_narrower(manager, admin_user):
    DashboardSettings.objects.create(
        user=admin_user, tiles=[{**place("revenue-per-day", 0, 0), "width": 3}, place("open-orders", 0, 3)]
    )

    resize(manager, "open-orders", 2, 2)

    assert stored_layout(admin_user) == {"revenue-per-day": (0, 0), "open-orders": (0, 2)}
    assert stored_widths(admin_user) == {"revenue-per-day": 2, "open-orders": 2}


def test_a_tile_growing_to_the_left_keeps_its_right_edge_and_pushes_a_covered_neighbour(manager, admin_user):
    switch_tiles(admin_user, WITH_A_FREE_CELL)
    resize(manager, "out-of-stock", 0, 3, 2)

    # Reviews to moderate stood in the new first column and moves on to the next free cell behind its place.
    assert stored_layout(admin_user) == {**WITH_A_FREE_CELL, "out-of-stock": (2, 0), "reviews-to-moderate": (4, 0)}


def test_moving_and_switching_keep_the_width_of_a_tile(manager, admin_user):
    resize(manager, "latest-orders", 1, 1)
    move(manager, "latest-orders", 1, 2)
    switch_on(manager, DEFAULT_KEYS)

    assert stored_layout(admin_user)["latest-orders"] == (1, 2)
    assert stored_widths(admin_user)["latest-orders"] == 1


@pytest.mark.parametrize(
    "key, col, width",
    [
        ("no-such-tile", 0, 2),
        ("", 0, 2),
        ("open-orders", 0, 0),
        ("open-orders", 0, 5),
        ("open-orders", 3, 2),  # reaches out of the grid
        ("open-orders", -1, 2),
        ("open-orders", 0, "x"),
        ("open-orders", "x", 2),
    ],
)
def test_an_invalid_resize_is_refused(manager, admin_user, key, col, width):
    response = resize(manager, key, col, width)

    assert response.status_code == 400
    assert not DashboardSettings.objects.filter(user=admin_user).exists()


def test_resizing_needs_post(manager):
    assert manager.get(reverse("lfs_manage_dashboard_resize")).status_code == 405


# Choosing the height of a tile


def test_each_tile_spans_its_rows(manager, admin_user):
    DashboardSettings.objects.create(user=admin_user, tiles=[{**place("top-products", 0, 1, height=3), "width": 2}])

    content = customize(manager).content.decode()

    assert 'data-row="0" data-col="1" style="--row: 1; --col: 2; --span: 2; --rowspan: 3;"' in content
    assert content.count('data-edge="bottom"') == 1
    # The cells below the tile are taken; free are the cells next to it and those of one more row below.
    for row in range(3):
        assert f'dashboard-free-cell" data-row="{row}" data-col="1"' not in content
        assert f'dashboard-free-cell" data-row="{row}" data-col="0"' in content
    assert 'dashboard-free-cell" data-row="3" data-col="1"' in content
    assert 'data-row="4"' not in content


def test_a_taller_tile_takes_the_free_cells_below(manager, admin_user):
    DashboardSettings.objects.create(user=admin_user, tiles=[place("open-orders", 0, 0)])

    response = resize(manager, "open-orders", 0, 1, 3)

    assert stored_layout(admin_user) == {"open-orders": (0, 0)}
    assert stored_heights(admin_user) == {"open-orders": 3}
    assert sizes(response) == {"open-orders": (1, 3)}
    assert sizes(dashboard(manager)) == {"open-orders": (1, 3)}


def test_a_lower_tile_frees_the_cells_it_no_longer_takes(manager, admin_user):
    response = resize(manager, "latest-orders", 1, 2, 1)

    assert stored_layout(admin_user) == DEFAULT_LAYOUT
    assert stored_heights(admin_user)["latest-orders"] == 1
    content = response.content.decode()
    assert 'dashboard-free-cell" data-row="1" data-col="1"' in content
    assert 'dashboard-free-cell" data-row="1" data-col="2"' in content


def test_a_taller_tile_makes_a_tall_tile_below_it_lower(manager, admin_user):
    DashboardSettings.objects.create(
        user=admin_user, tiles=[place("open-orders", 0, 0), {**place("revenue-per-day", 1, 0, height=2), "width": 2}]
    )

    resize(manager, "open-orders", 0, 1, 2)

    # Revenue per day gives up the row it loses and keeps its bottom edge and its width.
    assert stored_layout(admin_user) == {"open-orders": (0, 0), "revenue-per-day": (2, 0)}
    assert stored_heights(admin_user) == {"open-orders": 2, "revenue-per-day": 1}
    assert stored_widths(admin_user)["revenue-per-day"] == 2


def test_a_tile_below_without_cells_left_moves_on_with_its_size(manager, admin_user):
    DashboardSettings.objects.create(
        user=admin_user,
        tiles=[
            {**place("open-orders", 0, 0), "width": 2},
            {**place("revenue-per-day", 1, 0), "width": 2},
            place("revenue-today", 2, 0),
        ],
    )

    resize(manager, "open-orders", 0, 2, 2)

    # Revenue per day keeps no cell and moves to the next free cells behind its place.
    assert stored_layout(admin_user) == {"open-orders": (0, 0), "revenue-per-day": (1, 2), "revenue-today": (2, 0)}
    assert (stored_widths(admin_user)["revenue-per-day"], stored_heights(admin_user)["revenue-per-day"]) == (2, 1)


def test_a_wider_tile_below_a_taller_one_gets_narrower(manager, admin_user):
    DashboardSettings.objects.create(
        user=admin_user, tiles=[place("open-orders", 0, 0), {**place("revenue-per-day", 1, 0), "width": 2}]
    )

    resize(manager, "open-orders", 0, 1, 2)

    # Revenue per day loses the cell below Open orders and keeps the other one, as it would to a wider tile.
    assert stored_layout(admin_user) == {"open-orders": (0, 0), "revenue-per-day": (1, 1)}
    assert stored_widths(admin_user)["revenue-per-day"] == 1


def test_a_taller_tile_makes_a_wider_tile_below_it_lower_rather_than_split(manager, admin_user):
    DashboardSettings.objects.create(
        user=admin_user, tiles=[place("open-orders", 0, 1), {**place("revenue-per-day", 1, 0, height=2), "width": 4}]
    )

    resize(manager, "open-orders", 1, 1, 2)

    # Narrowing would split Revenue per day around Open orders; giving up its first row keeps it whole.
    assert stored_layout(admin_user) == {"open-orders": (0, 1), "revenue-per-day": (2, 0)}
    assert (stored_widths(admin_user)["revenue-per-day"], stored_heights(admin_user)["revenue-per-day"]) == (4, 1)


def test_a_wider_tile_makes_a_tall_neighbour_narrower_over_all_its_rows(manager, admin_user):
    DashboardSettings.objects.create(
        user=admin_user,
        tiles=[place("open-orders", 0, 0, height=2), {**place("revenue-per-day", 0, 1, height=2), "width": 2}],
    )

    resize(manager, "open-orders", 0, 2, 2)

    assert stored_layout(admin_user) == {"open-orders": (0, 0), "revenue-per-day": (0, 2)}
    assert stored_widths(admin_user) == {"open-orders": 2, "revenue-per-day": 1}
    assert stored_heights(admin_user) == {"open-orders": 2, "revenue-per-day": 2}


def test_moving_switching_and_swapping_keep_the_height_of_a_tile(manager, admin_user):
    DashboardSettings.objects.create(
        user=admin_user, tiles=[place("open-orders", 0, 0, height=3), place("revenue-today", 0, 1)]
    )

    move(manager, "open-orders", 0, 2)
    switch_on(manager, ["open-orders", "revenue-today", "revenue-month"])
    assert stored_heights(admin_user) == {"open-orders": 3, "revenue-today": 1, "revenue-month": 1}

    move(manager, "revenue-today", 0, 2)  # onto Open orders: the two swap places and sizes

    assert stored_layout(admin_user) == {"revenue-today": (0, 2), "open-orders": (0, 1), "revenue-month": (0, 0)}
    assert stored_heights(admin_user) == {"revenue-today": 3, "open-orders": 1, "revenue-month": 1}


def test_a_tall_tile_dropped_on_a_free_cell_pushes_the_tiles_below_it(manager, admin_user):
    DashboardSettings.objects.create(
        user=admin_user, tiles=[place("open-orders", 0, 0, height=2), place("revenue-today", 1, 1)]
    )

    move(manager, "open-orders", 0, 1)

    # Revenue today stood in the second row of the new place and moves into the cells Open orders left.
    assert stored_layout(admin_user) == {"open-orders": (0, 1), "revenue-today": (0, 0)}


def test_a_tile_can_be_dropped_one_row_below_the_lowest_tile(manager, admin_user):
    DashboardSettings.objects.create(
        user=admin_user, tiles=[place("open-orders", 0, 0, height=3), place("revenue-today", 0, 1)]
    )

    move(manager, "revenue-today", 3, 1)

    assert stored_layout(admin_user)["revenue-today"] == (3, 1)


def test_switching_on_puts_a_tall_tile_into_the_first_free_cells_of_its_height(manager, admin_user):
    DashboardSettings.objects.create(
        user=admin_user, tiles=[place("revenue-today", 0, 0), place("revenue-month", 1, 1)]
    )

    switch_on(manager, ["revenue-today", "revenue-month", "open-orders"])

    # Open orders (two rows) does not fit into the free cell (0, 1), above Revenue this month.
    assert stored_layout(admin_user)["open-orders"] == (0, 2)
    assert stored_heights(admin_user)["open-orders"] == 2


@pytest.mark.parametrize("height", [0, 4, -1, "x", ""])
def test_an_invalid_height_is_refused(manager, admin_user, height):
    DashboardSettings.objects.create(user=admin_user, tiles=[place("open-orders", 0, 0)])

    response = resize(manager, "open-orders", 0, 1, height)

    assert response.status_code == 400
    assert stored_heights(admin_user) == {"open-orders": 1}


def test_a_resize_without_a_height_is_refused(manager, admin_user):
    DashboardSettings.objects.create(user=admin_user, tiles=[place("open-orders", 0, 0)])

    response = manager.post(reverse("lfs_manage_dashboard_resize"), {"tile": "open-orders", "col": 0, "width": 2})

    assert response.status_code == 400
    assert DashboardSettings.objects.get(user=admin_user).tiles == [place("open-orders", 0, 0)]


@pytest.mark.parametrize("height", [0, 4, "2", True])
def test_a_stored_entry_with_an_invalid_height_is_ignored(manager, admin_user, height):
    DashboardSettings.objects.create(
        user=admin_user, tiles=[place("revenue-today", 0, 0), {**place("open-orders", 1, 0), "height": height}]
    )

    assert layout(dashboard(manager)) == {"revenue-today": (0, 0)}


def test_a_stored_tile_reaching_into_a_taller_one_above_is_ignored(manager, admin_user):
    DashboardSettings.objects.create(
        user=admin_user, tiles=[place("open-orders", 0, 0, height=2), place("revenue-today", 1, 0)]
    )

    assert layout(dashboard(manager)) == {"open-orders": (0, 0)}


@pytest.mark.parametrize(
    "row, height, top_edge",
    [
        (0, 1, False),  # can neither grow over the top of the grid nor shrink
        (0, 2, True),  # shrinks by its top edge
        (1, 1, True),  # grows into the row above
    ],
)
def test_a_tile_at_the_top_of_the_grid_has_a_top_edge_only_when_it_can_shrink(
    manager, admin_user, row, height, top_edge
):
    DashboardSettings.objects.create(user=admin_user, tiles=[place("open-orders", row, 0, height=height)])

    content = customize(manager).content.decode()

    assert content.count('data-edge="top"') == (1 if top_edge else 0)


def test_a_tile_growing_up_takes_the_rows_above_and_keeps_its_bottom(manager, admin_user):
    DashboardSettings.objects.create(user=admin_user, tiles=[place("open-orders", 2, 0), place("revenue-today", 0, 1)])

    response = resize(manager, "open-orders", 0, 1, 3, row=0)

    assert stored_layout(admin_user) == {"open-orders": (0, 0), "revenue-today": (0, 1)}
    assert stored_heights(admin_user)["open-orders"] == 3
    assert sizes(response)["open-orders"] == (1, 3)


def test_a_tile_growing_up_pushes_a_tile_above_it_out_of_the_way(manager, admin_user):
    DashboardSettings.objects.create(user=admin_user, tiles=[place("revenue-today", 0, 0), place("open-orders", 1, 0)])

    resize(manager, "open-orders", 0, 1, 2, row=0)

    # Revenue today keeps no cell and moves to the next free cell behind its place.
    assert stored_layout(admin_user) == {"open-orders": (0, 0), "revenue-today": (0, 1)}


def test_a_tile_growing_up_makes_a_tall_tile_above_it_lower(manager, admin_user):
    DashboardSettings.objects.create(
        user=admin_user, tiles=[place("revenue-per-day", 0, 0, height=2), place("open-orders", 2, 0)]
    )

    resize(manager, "open-orders", 0, 1, 2, row=1)

    # Revenue per day gives up the row it loses and keeps its top row.
    assert stored_layout(admin_user) == {"revenue-per-day": (0, 0), "open-orders": (1, 0)}
    assert stored_heights(admin_user) == {"revenue-per-day": 1, "open-orders": 2}


def test_a_tile_shrunk_from_the_top_frees_the_rows_above(manager, admin_user):
    DashboardSettings.objects.create(user=admin_user, tiles=[place("open-orders", 0, 0, height=3)])

    response = resize(manager, "open-orders", 0, 1, 1, row=2)

    assert stored_layout(admin_user) == {"open-orders": (2, 0)}
    assert stored_heights(admin_user) == {"open-orders": 1}
    content = response.content.decode()
    assert 'dashboard-free-cell" data-row="0" data-col="0"' in content
    assert 'dashboard-free-cell" data-row="1" data-col="0"' in content


@pytest.mark.parametrize("row, height", [(-1, 2), ("x", 1), (0, 4)])
def test_an_invalid_top_row_is_refused(manager, admin_user, row, height):
    DashboardSettings.objects.create(user=admin_user, tiles=[place("open-orders", 1, 0)])

    response = resize(manager, "open-orders", 0, 1, height, row=row)

    assert response.status_code == 400
    assert DashboardSettings.objects.get(user=admin_user).tiles == [place("open-orders", 1, 0)]


# Stored layouts from before tiles had a height


def test_an_old_layout_gives_each_tile_its_default_height_and_moves_the_rows_below_apart(manager, admin_user):
    DashboardSettings.objects.create(
        user=admin_user,
        tiles=[
            old_place("revenue-today", 0, 0),
            old_place("revenue-month", 0, 1),
            old_place("open-orders", 1, 0),  # two rows by default
            old_place("latest-orders", 1, 1, width=2),  # two rows by default
            old_place("revenue-year", 2, 3),
            old_place("revenue-per-day", 4, 0, width=2),  # the row 3 before stays free
        ],
    )

    response = dashboard(manager)

    # Each old row becomes as many rows as its highest tile has by default; the tiles keep their order and columns.
    assert layout(response) == {
        "revenue-today": (0, 0),
        "revenue-month": (0, 1),
        "open-orders": (1, 0),
        "latest-orders": (1, 1),
        "revenue-year": (3, 3),
        "revenue-per-day": (5, 0),
    }
    assert sizes(response) == {
        "revenue-today": (1, 1),
        "revenue-month": (1, 1),
        "open-orders": (1, 2),
        "latest-orders": (2, 2),
        "revenue-year": (1, 1),
        "revenue-per-day": (2, 2),
    }


def test_an_old_layout_is_stored_with_heights_on_the_next_change(manager, admin_user):
    DashboardSettings.objects.create(
        user=admin_user, tiles=[old_place("open-orders", 0, 0), old_place("revenue-today", 1, 0)]
    )

    resize(manager, "revenue-today", 0, 2)

    assert stored_layout(admin_user) == {"open-orders": (0, 0), "revenue-today": (2, 0)}
    assert stored_heights(admin_user) == {"open-orders": 2, "revenue-today": 1}


# Reset, other users, permission


def test_reset_restores_the_defaults_and_stays_in_the_customize_mode(manager, admin_user):
    DashboardSettings.objects.create(user=admin_user, tiles=[place("revenue-year", 0, 0)])

    response = manager.post(reverse("lfs_manage_dashboard_reset"))

    assert not DashboardSettings.objects.filter(user=admin_user).exists()
    assert layout(response) == DEFAULT_LAYOUT
    sidebar = response.content.decode().split('id="dashboard-sidebar"')[1]
    assert sidebar.count(" checked") == len(DEFAULT_KEYS)


def test_reset_needs_post(manager):
    assert manager.get(reverse("lfs_manage_dashboard_reset")).status_code == 405


def test_changes_leave_another_users_settings_alone(manager, admin_user):
    other = User.objects.create_user("other", is_staff=True, is_superuser=True)
    DashboardSettings.objects.create(user=other, tiles=[place("top-products", 0, 0)])

    switch_on(manager, ["open-orders", "top-products"])
    move(manager, "top-products", 2, 0)
    manager.post(reverse("lfs_manage_dashboard_reset"))

    assert stored_layout(other) == {"top-products": (0, 0)}
    assert not DashboardSettings.objects.filter(user=admin_user).exists()


def test_another_users_settings_do_not_change_my_dashboard(manager):
    other = User.objects.create_user("other", is_staff=True, is_superuser=True)
    DashboardSettings.objects.create(user=other, tiles=[place("top-products", 0, 0)])

    assert layout(dashboard(manager)) == DEFAULT_LAYOUT


def test_hidden_tiles_are_not_computed(manager, admin_user, mocker):
    DashboardSettings.objects.create(user=admin_user, tiles=[place("reviews-to-moderate", 0, 0)])
    computed = [
        mocker.spy(module, name)
        for module, name in (
            (services, "get_open_orders"),
            (stock, "count_out_of_stock"),
            (stock, "get_low_stock"),
            (services, "get_due_rating_mails"),
            (figures, "get_period_revenue"),
            (figures, "get_average_order_value"),
            (services, "get_daily_revenue"),
            (services, "get_monthly_revenue"),
            (services, "get_latest_orders"),
            (figures, "get_top_products"),
            (services, "get_new_customers"),
        )
    ]
    reviews = mocker.spy(services, "get_reviews_to_moderate")

    dashboard(manager)

    assert reviews.call_count == 1
    assert [spy.call_count for spy in computed] == [0] * len(computed)


@pytest.mark.parametrize(
    "method, url_name, data",
    [
        ("get", "lfs_manage_dashboard_customize", {}),
        ("post", "lfs_manage_dashboard_customize", {"tiles": ["revenue-today"]}),
        ("post", "lfs_manage_dashboard_move", {"tile": "open-orders", "row": 1, "col": 0}),
        ("post", "lfs_manage_dashboard_resize", {"tile": "open-orders", "col": 0, "width": 2}),
        ("post", "lfs_manage_dashboard_reset", {}),
    ],
)
def test_a_user_without_the_manage_permission_is_refused(client, shop, method, url_name, data):
    customer = User.objects.create_user("customer", password="secret")
    DashboardSettings.objects.create(user=customer, tiles=[place("open-orders", 0, 0)])
    client.force_login(customer)

    response = getattr(client, method)(reverse(url_name), data)

    assert response.status_code == 302
    assert "login" in response["Location"]
    assert stored_layout(customer) == {"open-orders": (0, 0)}
