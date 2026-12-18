"""The tiles of the management dashboard and which of them a user sees.

Every tile is an entry of ``TILES``: a stable key (stored in the user's ``DashboardSettings``), a title, a template
snippet and a function that returns the data of the snippet. The dashboard is a grid of ``COLUMNS`` columns; each
tile the user sees stands in a cell (the row and column of its top left cell) and takes 1 to ``COLUMNS`` columns and
1 to ``MAX_HEIGHT`` rows of the grid, whose rows are all of the same height; ``Tile.width`` and ``Tile.height`` are
the default size, which each user can change. Cells may stay free, and nothing moves up into them. The dashboard
computes the data only for the tiles a user sees. A user without settings sees the tiles with ``default=True``, placed
in the order of ``TILES`` into the first free cells.
"""

import datetime
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from itertools import count
from typing import Literal, NamedTuple

from django.contrib.auth.models import AbstractBaseUser, AnonymousUser
from django.http import HttpRequest
from django.utils import timezone
from django.utils.functional import Promise
from django.utils.translation import pgettext_lazy

from lfs.catalog import stock
from lfs.core.utils import get_default_shop
from lfs.manage.dashboard import services
from lfs.manage.dashboard.weather import describe, get_weather
from lfs.manage.models import DashboardSettings
from lfs.order import figures


@dataclass(frozen=True)
class Tile:
    """A tile of the dashboard.

    ``key`` is stored per user and must never change. ``template`` is rendered with ``tile`` (this tile) and
    ``data`` (what ``get_data`` returns for the current request). ``default`` tiles are shown to users who never
    customized their dashboard. ``width`` is the number of columns the tile takes by default, ``height`` the number
    of rows: lists and charts take two, so they show their content without a scroll bar.
    """

    key: str
    title: str | Promise
    template: str
    get_data: Callable[[HttpRequest], Mapping[str, object]]
    default: bool = False
    width: int = 1
    height: int = 1


def _greeting(request: HttpRequest) -> Mapping[str, object]:
    shop = get_default_shop(request)
    weather = get_weather(shop.city, shop.default_country.code if shop.default_country else None)
    return {
        "salutation": services.get_salutation(),
        "name": request.user.first_name or request.user.get_username(),
        "weather": weather,
        "weather_description": describe(weather["code"]) if weather else None,
        "tasks": services.get_todays_tasks(shop),
    }


def _open_orders(request: HttpRequest) -> Mapping[str, object]:
    return {"open_orders": services.get_open_orders()}


def _reviews_to_moderate(request: HttpRequest) -> Mapping[str, object]:
    return {"count": services.get_reviews_to_moderate()}


def _out_of_stock(request: HttpRequest) -> Mapping[str, object]:
    total = stock.count_out_of_stock()
    return {
        "managed": total is not None,
        "products": stock.get_out_of_stock() if total else [],
        "total": total or 0,
    }


def _due_rating_mails(request: HttpRequest) -> Mapping[str, object]:
    return {
        "count": services.get_due_rating_mails(get_default_shop(request)),
        "sent": services.get_sent_rating_mails(),
    }


def _so_far(period: Literal["today", "month", "year"]) -> tuple[datetime.date, datetime.date, datetime.datetime]:
    """The first and the last day of today, this month or this year so far, and the current local moment."""
    now = timezone.localtime()
    return services.period_start(now, period).date(), now.date(), now


def _revenue(period: Literal["today", "month", "year"]) -> Mapping[str, object]:
    """The revenue of the period so far against the previous year up to the same moment."""
    start, end, now = _so_far(period)
    return {"period": figures.get_period_revenue(start, end, until=now)}


def _revenue_today(request: HttpRequest) -> Mapping[str, object]:
    return _revenue("today")


def _revenue_month(request: HttpRequest) -> Mapping[str, object]:
    return _revenue("month")


def _revenue_year(request: HttpRequest) -> Mapping[str, object]:
    return _revenue("year")


def _average_order_value(request: HttpRequest) -> Mapping[str, object]:
    start, end, now = _so_far("year")
    return {"average": figures.get_average_order_value(start, end, until=now)}


def _revenue_per_day(request: HttpRequest) -> Mapping[str, object]:
    return {"chart": services.get_daily_revenue()}


def _revenue_per_month(request: HttpRequest) -> Mapping[str, object]:
    return {"chart": services.get_monthly_revenue()}


def _latest_orders(request: HttpRequest) -> Mapping[str, object]:
    return {"orders": services.get_latest_orders()}


def _latest_reviews(request: HttpRequest) -> Mapping[str, object]:
    return {"reviews": services.get_latest_reviews()}


def _shelf_warmers(request: HttpRequest) -> Mapping[str, object]:
    return {"products": stock.get_shelf_warmers()}


def _orders_per_day(request: HttpRequest) -> Mapping[str, object]:
    return {"chart": services.get_daily_orders()}


def _low_stock(request: HttpRequest) -> Mapping[str, object]:
    threshold = get_low_stock_threshold(request.user)
    return {
        "products": stock.get_low_stock(threshold),
        "total": stock.count_low_stock(threshold),
        "threshold": threshold,
        "max_threshold": MAX_LOW_STOCK_THRESHOLD,
    }


def _quick_links(request: HttpRequest) -> Mapping[str, object]:
    return {}  # the links are fixed in the template


def _top_products(request: HttpRequest) -> Mapping[str, object]:
    today = timezone.localtime().date()
    first_day = today - datetime.timedelta(days=services.CHART_DAYS - 1)
    return {"products": figures.get_top_products(first_day, today)}


def _back_in_stock(request: HttpRequest) -> Mapping[str, object]:
    return services.get_back_in_stock_waiting()


def _new_customers(request: HttpRequest) -> Mapping[str, object]:
    return {"count": services.get_new_customers()}


_SNIPPETS = "manage/dashboard/tiles/"

# All tiles, in their default order. A plain list, so tiles can be added from elsewhere later.
TILES: list[Tile] = [
    Tile(
        "greeting", pgettext_lazy("manage", "Greeting"), _SNIPPETS + "greeting.html", _greeting, default=True, height=2
    ),
    Tile(
        "latest-orders",
        pgettext_lazy("manage", "Latest orders"),
        _SNIPPETS + "latest_orders.html",
        _latest_orders,
        default=True,
        width=2,
        height=2,
    ),
    Tile(
        "open-orders",
        pgettext_lazy("manage", "Open orders"),
        _SNIPPETS + "open_orders.html",
        _open_orders,
        default=True,
        height=2,
    ),
    Tile(
        "reviews-to-moderate",
        pgettext_lazy("manage", "Reviews to moderate"),
        _SNIPPETS + "reviews_to_moderate.html",
        _reviews_to_moderate,
        default=True,
    ),
    Tile(
        "out-of-stock",
        pgettext_lazy("manage", "Out of stock"),
        _SNIPPETS + "out_of_stock.html",
        _out_of_stock,
        default=True,
        width=2,
        height=2,
    ),
    Tile(
        "due-rating-mails",
        pgettext_lazy("manage", "Due rating mails"),
        _SNIPPETS + "due_rating_mails.html",
        _due_rating_mails,
        default=True,
    ),
    Tile(
        "quick-links",
        pgettext_lazy("manage", "Quick links"),
        _SNIPPETS + "quick_links.html",
        _quick_links,
        default=True,
        height=2,
    ),
    Tile(
        "revenue-today",
        pgettext_lazy("manage", "Revenue today"),
        _SNIPPETS + "revenue.html",
        _revenue_today,
        default=True,
    ),
    Tile(
        "revenue-month",
        pgettext_lazy("manage", "Revenue this month"),
        _SNIPPETS + "revenue.html",
        _revenue_month,
        default=True,
    ),
    Tile(
        "revenue-year",
        pgettext_lazy("manage", "Revenue this year"),
        _SNIPPETS + "revenue.html",
        _revenue_year,
        default=True,
    ),
    Tile(
        "average-order-value",
        pgettext_lazy("manage", "Average order value this year"),
        _SNIPPETS + "average_order_value.html",
        _average_order_value,
        default=True,
    ),
    Tile(
        "revenue-per-day",
        pgettext_lazy("manage", "Revenue per day against the previous year"),
        _SNIPPETS + "revenue_per_day.html",
        _revenue_per_day,
        default=True,
        width=2,
        height=2,
    ),
    Tile(
        "revenue-per-month",
        pgettext_lazy("manage", "Revenue per month against the previous year"),
        _SNIPPETS + "revenue_per_month.html",
        _revenue_per_month,
        default=True,
        width=2,
        height=2,
    ),
    Tile(
        "new-customers",
        pgettext_lazy("manage", "New customers of the last 30 days"),
        _SNIPPETS + "new_customers.html",
        _new_customers,
    ),
    Tile(
        "top-products",
        pgettext_lazy("manage", "Top products of the last 30 days"),
        _SNIPPETS + "top_products.html",
        _top_products,
        width=2,
        height=2,
    ),
    Tile(
        "latest-reviews",
        pgettext_lazy("manage", "Latest reviews"),
        _SNIPPETS + "latest_reviews.html",
        _latest_reviews,
        width=2,
        height=2,
    ),
    Tile(
        "shelf-warmers",
        pgettext_lazy("manage", "Shelf warmers: not sold for 90 days"),
        _SNIPPETS + "shelf_warmers.html",
        _shelf_warmers,
        width=2,
        height=2,
    ),
    Tile(
        "orders-per-day",
        pgettext_lazy("manage", "Orders per day against the previous year"),
        _SNIPPETS + "orders_per_day.html",
        _orders_per_day,
        width=2,
        height=2,
    ),
    Tile(
        "low-stock", pgettext_lazy("manage", "Low stock"), _SNIPPETS + "low_stock.html", _low_stock, width=2, height=2
    ),
    Tile(
        "back-in-stock",
        pgettext_lazy("manage", "Waiting for products"),
        _SNIPPETS + "back_in_stock.html",
        _back_in_stock,
        default=True,
        width=4,
    ),
]


# The number of columns of the dashboard's grid, and the most rows a tile can take.
COLUMNS = 4
MAX_HEIGHT = 3


class Placement(NamedTuple):
    """A tile the user sees, the row and column of its top left cell (counted from 0) and the number of columns and
    rows it takes."""

    tile: Tile
    row: int
    col: int
    width: int
    height: int

    def cells(self) -> set[tuple[int, int]]:
        """The cells the tile takes."""
        return {(self.row + down, self.col + across) for down in range(self.height) for across in range(self.width)}


def _tiles_by_key() -> dict[str, Tile]:
    return {tile.key: tile for tile in TILES}


def _taken(placements: Iterable[Placement]) -> set[tuple[int, int]]:
    return set().union(*(placement.cells() for placement in placements))


def _is_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _fits(width: int, height: int, row: int, col: int) -> bool:
    return 1 <= width <= COLUMNS and 1 <= height <= MAX_HEIGHT and row >= 0 and 0 <= col <= COLUMNS - width


def _first_free(placement: Placement, taken: set[tuple[int, int]], after: tuple[int, int] = (0, -1)) -> Placement:
    """``placement`` moved to the first cells, row by row from the top left and behind the cell ``after``, that are
    free for its size."""
    for row in count(after[0]):
        for col in range(COLUMNS - placement.width + 1):
            moved = placement._replace(row=row, col=col)
            if (row, col) > after and not moved.cells() & taken:
                return moved
    raise AssertionError("unreachable")  # pragma: no cover


def _place_in_free_cells(tiles: Iterable[Tile], placements: list[Placement]) -> list[Placement]:
    """``placements`` plus ``tiles`` in their default size, each in the first free cells it fits into."""
    placements = list(placements)
    for tile in tiles:
        placements.append(_first_free(Placement(tile, 0, 0, tile.width, tile.height), _taken(placements)))
    return placements


def _sorted(placements: list[Placement]) -> list[Placement]:
    return sorted(placements, key=lambda placement: (placement.row, placement.col))


def get_layout(user: AbstractBaseUser | AnonymousUser) -> list[Placement]:
    """Returns the tiles ``user`` sees with their cells, row by row from the top left.

    Without settings these are the default tiles in the first free cells. Stored entries that are not valid (an
    unknown or repeated key, a cell outside the grid or one taken by an earlier entry, a width that is not 1 to
    ``COLUMNS``, a height that is not 1 to ``MAX_HEIGHT``) are ignored. An entry without a width has the tile's
    default width. A layout stored before tiles had a height (no entry has one) gets the default heights: each of
    its rows becomes as many rows as its highest tile takes, so no tile covers another (see ``_with_heights``).
    """
    settings = DashboardSettings.objects.filter(user_id=user.pk).first()
    if settings is None:
        return _place_in_free_cells([tile for tile in TILES if tile.default], [])
    entries = [entry for entry in settings.tiles if isinstance(entry, dict)] if isinstance(settings.tiles, list) else []
    old = not any("height" in entry for entry in entries)
    by_key = _tiles_by_key()
    placements: list[Placement] = []
    for entry in entries:
        tile, row, col = by_key.get(entry.get("key")), entry.get("row"), entry.get("col")
        if tile is None or any(placement.tile == tile for placement in placements):
            continue
        width = entry.get("width", tile.width)
        height = 1 if old else entry.get("height", tile.height)
        if not all(_is_int(value) for value in (row, col, width, height)) or not _fits(width, height, row, col):
            continue
        placement = Placement(tile, row, col, width, height)
        if not placement.cells() & _taken(placements):
            placements.append(placement)
    return _sorted(_with_heights(placements) if old else placements)


def _with_heights(placements: list[Placement]) -> list[Placement]:
    """The one row high ``placements`` of an old layout in their default heights: every row becomes as many rows as
    the highest default height of its tiles (an empty row stays one row), and the rows below move down by that."""
    last_row = max((placement.row for placement in placements), default=-1)
    heights = [max((p.tile.height for p in placements if p.row == row), default=1) for row in range(last_row + 1)]
    return [p._replace(row=sum(heights[: p.row]), height=p.tile.height) for p in placements]


def free_cells(placements: list[Placement]) -> list[tuple[int, int]]:
    """The free cells of the rows in use and of one more row below, to drop a tile on."""
    taken = _taken(placements)
    rows = _rows(placements) + 1
    return [(row, col) for row in range(rows) for col in range(COLUMNS) if (row, col) not in taken]


def _rows(placements: list[Placement]) -> int:
    """The number of rows in use: down to the bottom of the lowest tile."""
    return max((placement.row + placement.height for placement in placements), default=0)


def _known_keys(keys: Iterable[str]) -> set[str]:
    """``keys`` as a set; raises ``ValueError`` for a key that is not in ``TILES``."""
    keys = set(keys)
    unknown = keys - set(_tiles_by_key())
    if unknown:
        raise ValueError(f"Unknown dashboard tiles: {', '.join(sorted(unknown))}")
    return keys


def switch_tiles(user: AbstractBaseUser | AnonymousUser, keys: Iterable[str]) -> None:
    """Shows ``user`` exactly the tiles ``keys``: tiles already shown keep their cells, the cells of tiles switched
    off stay free, and tiles switched on go into the first free cells they fit into, in the order of ``TILES``.

    Raises ``ValueError`` for a key that is not in ``TILES``; nothing is stored then.
    """
    on = _known_keys(keys)
    kept = [placement for placement in get_layout(user) if placement.tile.key in on]
    shown = {placement.tile.key for placement in kept}
    _store(user, _place_in_free_cells([tile for tile in TILES if tile.key in on and tile.key not in shown], kept))


def _shown(layout: list[Placement], key: str) -> Placement:
    """The placement of the tile ``key`` in ``layout``; raises ``ValueError`` when the user does not see it."""
    placement = next((placement for placement in layout if placement.tile.key == key), None)
    if placement is None:
        raise ValueError(f"The dashboard tile {key} is not shown")
    return placement


def move_tile(user: AbstractBaseUser | AnonymousUser, key: str, row: int, col: int) -> None:
    """Moves the tile ``key`` of ``user`` to the cell ``row``, ``col``.

    Dropped on another tile (any of its cells), the two swap their places and sizes. Dropped on a free cell, the
    tile keeps its size and its top left cell is there; a tile that would reach out of the grid moves to the left
    until it fits. The tiles in its way then move into the cells it left, as far as they fit there, or else to the
    next free cells behind their own place, into new rows at the bottom when there are none. Free cells stay free,
    and nothing else moves.

    Raises ``ValueError`` when ``key`` is not a tile the user sees, or the cell lies outside the grid or more than
    one row below the last row in use.
    """
    layout = get_layout(user)
    moving = _shown(layout, key)
    if not (0 <= row <= _rows(layout) and 0 <= col < COLUMNS):
        raise ValueError(f"The cell {row}, {col} is outside the dashboard")
    others = [placement for placement in layout if placement != moving]
    target = next((placement for placement in others if (row, col) in placement.cells()), None)
    if target is not None:
        rest = [placement for placement in others if placement != target]
        _store(user, [*rest, target._replace(tile=moving.tile), moving._replace(tile=target.tile)])
        return
    moved = moving._replace(row=row, col=min(col, COLUMNS - moving.width))
    _store(user, _make_way(moved, others, room=moving.cells()))


def resize_tile(
    user: AbstractBaseUser | AnonymousUser, key: str, col: int, width: int, height: int, row: int | None = None
) -> None:
    """Makes the tile ``key`` of ``user`` take ``width`` columns from the column ``col`` and ``height`` rows from the
    row ``row`` (its own row when None).

    Dragging the right edge of a tile keeps its ``col``, dragging the left edge keeps its right end; dragging the
    bottom edge changes ``height`` only, dragging the top edge keeps its bottom. The cells the tile no longer takes
    become free. A tile standing in the cells it newly takes gives them up and keeps the rest of its cells, as long
    as they form a whole tile: it gets narrower when the tile grows sideways, lower when it grows up or down, or else
    the other way. One that loses all its cells, or would fall apart, moves to the next free cells behind its own
    place (row by row), into new rows at the bottom when there are none. Nothing else moves.

    Raises ``ValueError`` when ``key`` is not a tile the user sees, the cells reach out of the grid (also above its
    first row), or ``height`` is not 1 to ``MAX_HEIGHT``.
    """
    if not (width >= 1 and 0 <= col <= COLUMNS - width):
        raise ValueError(f"A dashboard tile cannot take {width} cells from the column {col}")
    if not 1 <= height <= MAX_HEIGHT:
        raise ValueError(f"A dashboard tile cannot take {height} rows")
    if row is not None and row < 0:
        raise ValueError(f"A dashboard tile cannot start in the row {row}")
    layout = get_layout(user)
    tile = _shown(layout, key)
    resized = tile._replace(row=tile.row if row is None else row, col=col, width=width, height=height)
    down = height != tile.height
    others = [_trimmed(placement, resized, down) for placement in layout if placement != tile]
    _store(user, _make_way(resized, others))


def _run(values: set[int]) -> range | None:
    """``values`` as a range when they are next to each other and not empty, else None."""
    if not values or max(values) - min(values) + 1 != len(values):
        return None
    return range(min(values), max(values) + 1)


def _trimmed(placement: Placement, resized: Placement, down: bool) -> Placement:
    """``placement`` without the cells of ``resized``: without the rows it shares with ``resized`` (lower) when
    ``resized`` grew ``down``, else without the columns (narrower), or the other way when the rest would not be a
    whole tile; unchanged when it keeps no cell or would fall apart (``_make_way`` moves it then)."""
    if not placement.cells() & resized.cells():
        return placement
    cols = set(range(placement.col, placement.col + placement.width))
    rows = set(range(placement.row, placement.row + placement.height))
    narrower = _run(cols - set(range(resized.col, resized.col + resized.width)))
    lower = _run(rows - set(range(resized.row, resized.row + resized.height)))
    candidates = [
        placement._replace(col=narrower.start, width=len(narrower)) if narrower else None,
        placement._replace(row=lower.start, height=len(lower)) if lower else None,
    ]
    if down:
        candidates.reverse()
    return next((candidate for candidate in candidates if candidate), placement)


def _make_way(placed: Placement, others: list[Placement], room: set[tuple[int, int]] | None = None) -> list[Placement]:
    """``others`` and ``placed``, with the tiles in the way of ``placed`` moved: each, row by row, into the first
    cells of ``room`` it fits into, or else to the next free cells behind its own place."""
    in_the_way = _sorted([placement for placement in others if placement.cells() & placed.cells()])
    kept = [placement for placement in others if placement not in in_the_way] + [placed]
    for pushed in in_the_way:
        free_room = (room or set()) - _taken(kept)
        candidates = (pushed._replace(row=row, col=col) for row, col in sorted(free_room))
        into_room = next((candidate for candidate in candidates if candidate.cells() <= free_room), None)
        kept.append(into_room or _first_free(pushed, _taken(kept), after=(pushed.row, pushed.col)))
    return kept


def _store(user: AbstractBaseUser | AnonymousUser, placements: list[Placement]) -> None:
    tiles = [
        {"key": p.tile.key, "row": p.row, "col": p.col, "width": p.width, "height": p.height}
        for p in _sorted(placements)
    ]
    DashboardSettings.objects.update_or_create(user_id=user.pk, defaults={"tiles": tiles})


# The highest low stock threshold a user can set.
MAX_LOW_STOCK_THRESHOLD = 9999


def get_low_stock_threshold(user: AbstractBaseUser | AnonymousUser) -> int:
    """Returns the highest stock amount the tile "Low stock" lists for ``user``."""
    threshold = DashboardSettings.objects.filter(user_id=user.pk).values_list("low_stock_threshold", flat=True).first()
    return threshold if threshold is not None else DashboardSettings._meta.get_field("low_stock_threshold").default


def set_low_stock_threshold(user: AbstractBaseUser | AnonymousUser, threshold: int) -> None:
    """Sets the highest stock amount the tile "Low stock" lists for ``user``.

    Raises ``ValueError`` when ``threshold`` is not 1 to ``MAX_LOW_STOCK_THRESHOLD``, or the user does not see the
    tile; nothing is stored then.
    """
    if not 1 <= threshold <= MAX_LOW_STOCK_THRESHOLD:
        raise ValueError(f"A low stock threshold must be 1 to {MAX_LOW_STOCK_THRESHOLD}")
    _shown(get_layout(user), "low-stock")
    DashboardSettings.objects.filter(user_id=user.pk).update(low_stock_threshold=threshold)


def reset_tiles(user: AbstractBaseUser | AnonymousUser) -> None:
    """Deletes the settings of ``user``, who sees the default layout again."""
    DashboardSettings.objects.filter(user_id=user.pk).delete()
