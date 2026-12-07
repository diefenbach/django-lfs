"""The tiles of the management dashboard and which of them a user sees.

Every tile is an entry of ``TILES``: a stable key (stored in the user's ``DashboardSettings``), a title, a template
snippet and a function that returns the data of the snippet. The dashboard is a grid of ``COLUMNS`` columns; each
tile the user sees stands in a cell (the row and column of its first cell) and takes 1 to ``COLUMNS`` cells of its
row; ``Tile.width`` is the default width, which each user can change. Cells may stay free, and nothing moves up into
them. The dashboard computes the data only for the tiles a
user sees. A user without settings sees the tiles with ``default=True``, placed in the order of ``TILES`` into the
first free cells.
"""

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from itertools import count
from typing import NamedTuple

from django.contrib.auth.models import AbstractBaseUser, AnonymousUser
from django.http import HttpRequest
from django.utils.functional import Promise
from django.utils.translation import gettext_lazy as _

from lfs.core.utils import get_default_shop
from lfs.manage.dashboard import services
from lfs.manage.dashboard.weather import describe, get_weather
from lfs.manage.models import DashboardSettings


@dataclass(frozen=True)
class Tile:
    """A tile of the dashboard.

    ``key`` is stored per user and must never change. ``template`` is rendered with ``tile`` (this tile) and
    ``data`` (what ``get_data`` returns for the current request). ``default`` tiles are shown to users who never
    customized their dashboard. ``width`` is the number of cells the tile takes in its row by default.
    """

    key: str
    title: str | Promise
    template: str
    get_data: Callable[[HttpRequest], Mapping[str, object]]
    default: bool = False
    width: int = 1


def _greeting(request: HttpRequest) -> Mapping[str, object]:
    shop = get_default_shop(request)
    weather = get_weather(shop.city, shop.default_country.code if shop.default_country else None)
    return {
        "salutation": services.get_salutation(),
        "name": request.user.first_name or request.user.get_username(),
        "weather": weather,
        "weather_description": describe(weather["code"]) if weather else None,
        "tasks": services.get_todays_tasks(),
    }


def _open_orders(request: HttpRequest) -> Mapping[str, object]:
    return {"open_orders": services.get_open_orders()}


def _reviews_to_moderate(request: HttpRequest) -> Mapping[str, object]:
    return {"count": services.get_reviews_to_moderate()}


def _out_of_stock(request: HttpRequest) -> Mapping[str, object]:
    return {"count": services.get_products_out_of_stock()}


def _due_rating_mails(request: HttpRequest) -> Mapping[str, object]:
    return {"count": services.get_due_rating_mails()}


def _revenue_today(request: HttpRequest) -> Mapping[str, object]:
    return {"period": services.get_period_revenue("today")}


def _revenue_month(request: HttpRequest) -> Mapping[str, object]:
    return {"period": services.get_period_revenue("month")}


def _revenue_year(request: HttpRequest) -> Mapping[str, object]:
    return {"period": services.get_period_revenue("year")}


def _average_order_value(request: HttpRequest) -> Mapping[str, object]:
    return {"average": services.get_average_order_value()}


def _revenue_per_day(request: HttpRequest) -> Mapping[str, object]:
    return {"chart": services.get_daily_revenue()}


def _revenue_per_month(request: HttpRequest) -> Mapping[str, object]:
    return {"chart": services.get_monthly_revenue()}


def _latest_orders(request: HttpRequest) -> Mapping[str, object]:
    return {"orders": services.get_latest_orders()}


def _latest_reviews(request: HttpRequest) -> Mapping[str, object]:
    return {"reviews": services.get_latest_reviews()}


def _shelf_warmers(request: HttpRequest) -> Mapping[str, object]:
    return {"products": services.get_shelf_warmers()}


def _orders_per_day(request: HttpRequest) -> Mapping[str, object]:
    return {"chart": services.get_daily_orders()}


def _low_stock(request: HttpRequest) -> Mapping[str, object]:
    threshold = get_low_stock_threshold(request.user)
    return {
        "products": services.get_low_stock(threshold),
        "threshold": threshold,
        "max_threshold": MAX_LOW_STOCK_THRESHOLD,
    }


def _quick_links(request: HttpRequest) -> Mapping[str, object]:
    return {}  # the links are fixed in the template


def _top_products(request: HttpRequest) -> Mapping[str, object]:
    return {"products": services.get_top_products()}


def _new_customers(request: HttpRequest) -> Mapping[str, object]:
    return {"count": services.get_new_customers()}


_SNIPPETS = "manage/dashboard/tiles/"

# All tiles, in their default order. A plain list, so tiles can be added from elsewhere later.
TILES: list[Tile] = [
    Tile("greeting", _("Greeting"), _SNIPPETS + "greeting.html", _greeting, default=True),
    Tile("open-orders", _("Open orders"), _SNIPPETS + "open_orders.html", _open_orders, default=True),
    Tile(
        "reviews-to-moderate",
        _("Reviews to moderate"),
        _SNIPPETS + "reviews_to_moderate.html",
        _reviews_to_moderate,
        default=True,
    ),
    Tile("out-of-stock", _("Out of stock"), _SNIPPETS + "out_of_stock.html", _out_of_stock, default=True),
    Tile(
        "due-rating-mails",
        _("Due rating mails"),
        _SNIPPETS + "due_rating_mails.html",
        _due_rating_mails,
        default=True,
    ),
    Tile("revenue-today", _("Revenue today"), _SNIPPETS + "revenue.html", _revenue_today, default=True),
    Tile("revenue-month", _("Revenue this month"), _SNIPPETS + "revenue.html", _revenue_month, default=True),
    Tile("revenue-year", _("Revenue this year"), _SNIPPETS + "revenue.html", _revenue_year, default=True),
    Tile(
        "revenue-per-day",
        _("Revenue per day against the previous year"),
        _SNIPPETS + "revenue_per_day.html",
        _revenue_per_day,
        default=True,
        width=2,
    ),
    Tile(
        "revenue-per-month",
        _("Revenue per month against the previous year"),
        _SNIPPETS + "revenue_per_month.html",
        _revenue_per_month,
        default=True,
        width=2,
    ),
    Tile(
        "average-order-value",
        _("Average order value this year"),
        _SNIPPETS + "average_order_value.html",
        _average_order_value,
        default=True,
    ),
    Tile(
        "new-customers",
        _("New customers of the last 30 days"),
        _SNIPPETS + "new_customers.html",
        _new_customers,
    ),
    Tile("latest-orders", _("Latest orders"), _SNIPPETS + "latest_orders.html", _latest_orders, default=True, width=2),
    Tile("quick-links", _("Quick links"), _SNIPPETS + "quick_links.html", _quick_links, default=True),
    Tile(
        "top-products",
        _("Top products of the last 30 days"),
        _SNIPPETS + "top_products.html",
        _top_products,
        width=2,
    ),
    Tile("latest-reviews", _("Latest reviews"), _SNIPPETS + "latest_reviews.html", _latest_reviews, width=2),
    Tile(
        "shelf-warmers",
        _("Shelf warmers: not sold for 90 days"),
        _SNIPPETS + "shelf_warmers.html",
        _shelf_warmers,
        width=2,
    ),
    Tile(
        "orders-per-day",
        _("Orders per day against the previous year"),
        _SNIPPETS + "orders_per_day.html",
        _orders_per_day,
        width=2,
    ),
    Tile("low-stock", _("Low stock"), _SNIPPETS + "low_stock.html", _low_stock, width=2),
]


# The number of columns of the dashboard's grid.
COLUMNS = 4


class Placement(NamedTuple):
    """A tile the user sees, the row and column of its first cell (counted from 0) and the number of cells it takes
    in its row."""

    tile: Tile
    row: int
    col: int
    width: int

    def cells(self) -> set[tuple[int, int]]:
        """The cells the tile takes."""
        return {(self.row, self.col + offset) for offset in range(self.width)}


def _tiles_by_key() -> dict[str, Tile]:
    return {tile.key: tile for tile in TILES}


def _taken(placements: Iterable[Placement]) -> set[tuple[int, int]]:
    return set().union(*(placement.cells() for placement in placements))


def _is_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _fits(width: int, row: int, col: int) -> bool:
    return 1 <= width <= COLUMNS and row >= 0 and 0 <= col <= COLUMNS - width


def _first_free(tile: Tile, width: int, taken: set[tuple[int, int]], after: tuple[int, int] = (0, -1)) -> Placement:
    """``tile`` in the first cells, row by row from the top left and behind the cell ``after``, that are free."""
    for row in count(after[0]):
        for col in range(COLUMNS - width + 1):
            placement = Placement(tile, row, col, width)
            if (row, col) > after and not placement.cells() & taken:
                return placement
    raise AssertionError("unreachable")  # pragma: no cover


def _place_in_free_cells(tiles: Iterable[Tile], placements: list[Placement]) -> list[Placement]:
    """``placements`` plus ``tiles`` in their default width, each in the first free cells it fits into."""
    placements = list(placements)
    for tile in tiles:
        placements.append(_first_free(tile, tile.width, _taken(placements)))
    return placements


def _sorted(placements: list[Placement]) -> list[Placement]:
    return sorted(placements, key=lambda placement: (placement.row, placement.col))


def get_layout(user: AbstractBaseUser | AnonymousUser) -> list[Placement]:
    """Returns the tiles ``user`` sees with their cells, row by row from the top left.

    Without settings these are the default tiles in the first free cells. Stored entries that are not valid (an
    unknown or repeated key, a cell outside the grid or one taken by an earlier entry, a width that is not 1 to
    ``COLUMNS``) are ignored. An entry without a width has the tile's default width.
    """
    settings = DashboardSettings.objects.filter(user_id=user.pk).first()
    if settings is None:
        return _place_in_free_cells([tile for tile in TILES if tile.default], [])
    by_key = _tiles_by_key()
    placements: list[Placement] = []
    for entry in settings.tiles if isinstance(settings.tiles, list) else []:
        if not isinstance(entry, dict):
            continue
        tile, row, col = by_key.get(entry.get("key")), entry.get("row"), entry.get("col")
        if tile is None or any(placement.tile == tile for placement in placements):
            continue
        width = entry.get("width", tile.width)
        if not all(_is_int(value) for value in (row, col, width)) or not _fits(width, row, col):
            continue
        placement = Placement(tile, row, col, width)
        if not placement.cells() & _taken(placements):
            placements.append(placement)
    return _sorted(placements)


def free_cells(placements: list[Placement]) -> list[tuple[int, int]]:
    """The free cells of the rows in use and of one more row below, to drop a tile on."""
    taken = _taken(placements)
    rows = max((placement.row for placement in placements), default=-1) + 2
    return [(row, col) for row in range(rows) for col in range(COLUMNS) if (row, col) not in taken]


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

    Dropped on another tile (any of its cells), the two swap their places and widths. Dropped on a free cell, the
    tile keeps its width and its first cell is there; a tile that would reach out of the grid moves to the left
    until it fits. The tiles in its way then move into the cells it left, as far as they fit there, or else to the
    next free cells behind their own place, into new rows at the bottom when there are none. Free cells stay free,
    and nothing else moves.

    Raises ``ValueError`` when ``key`` is not a tile the user sees, or the cell lies outside the grid or more than
    one row below the last row in use.
    """
    layout = get_layout(user)
    moving = _shown(layout, key)
    last_row = max(placement.row for placement in layout)
    if not (0 <= row <= last_row + 1 and 0 <= col < COLUMNS):
        raise ValueError(f"The cell {row}, {col} is outside the dashboard")
    others = [placement for placement in layout if placement != moving]
    target = next((placement for placement in others if (row, col) in placement.cells()), None)
    if target is not None:
        rest = [placement for placement in others if placement != target]
        _store(user, [*rest, target._replace(tile=moving.tile), moving._replace(tile=target.tile)])
        return
    moved = moving._replace(row=row, col=min(col, COLUMNS - moving.width))
    _store(user, _make_way(moved, others, room=moving.cells()))


def resize_tile(user: AbstractBaseUser | AnonymousUser, key: str, col: int, width: int) -> None:
    """Makes the tile ``key`` of ``user`` start at the column ``col`` of its row and take ``width`` cells.

    Dragging the right edge of a tile keeps its ``col``, dragging the left edge keeps its right end. The cells the
    tile no longer takes become free. A tile standing in the cells it newly takes gets narrower by the cells it
    loses; one that loses all its cells moves to the next free cells behind its own place (row by row), into new rows
    at the bottom when there are none. Nothing else moves.

    Raises ``ValueError`` when ``key`` is not a tile the user sees, or the cells reach out of the grid.
    """
    if not (width >= 1 and 0 <= col <= COLUMNS - width):
        raise ValueError(f"A dashboard tile cannot take {width} cells from the column {col}")
    layout = get_layout(user)
    tile = _shown(layout, key)
    resized = tile._replace(col=col, width=width)
    others = [_narrowed(placement, resized.cells()) for placement in layout if placement != tile]
    _store(user, _make_way(resized, others))


def _narrowed(placement: Placement, lost: set[tuple[int, int]]) -> Placement:
    """``placement`` without the cells ``lost``, as long as it keeps at least one; unchanged otherwise. The cells it
    keeps are next to each other, as ``lost`` is a run of cells that reaches over one end of ``placement``."""
    kept = sorted(col for _, col in placement.cells() - lost)
    if not kept or len(kept) == placement.width:
        return placement
    return placement._replace(col=kept[0], width=len(kept))


def _make_way(placed: Placement, others: list[Placement], room: set[tuple[int, int]] | None = None) -> list[Placement]:
    """``others`` and ``placed``, with the tiles in the way of ``placed`` moved: each, row by row, into the first
    cells of ``room`` it fits into, or else to the next free cells behind its own place."""
    in_the_way = _sorted([placement for placement in others if placement.cells() & placed.cells()])
    kept = [placement for placement in others if placement not in in_the_way] + [placed]
    for pushed in in_the_way:
        free_room = (room or set()) - _taken(kept)
        candidates = (pushed._replace(row=row, col=col) for row, col in sorted(free_room))
        into_room = next((candidate for candidate in candidates if candidate.cells() <= free_room), None)
        after = (pushed.row, pushed.col)
        kept.append(into_room or _first_free(pushed.tile, pushed.width, _taken(kept), after=after))
    return kept


def _store(user: AbstractBaseUser | AnonymousUser, placements: list[Placement]) -> None:
    tiles = [{"key": p.tile.key, "row": p.row, "col": p.col, "width": p.width} for p in _sorted(placements)]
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
