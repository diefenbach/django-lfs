"""The start page of the management: what the shop manager has to do and how the shop is going.

Each user lays out their dashboard on a grid (``lfs.manage.dashboard.tiles``). Customize switches the dashboard into
the customize mode: a sidebar with a switch for every tile, and the tiles, draggable anywhere, over the free cells they
can be dropped on, and edges on each tile to drag it wider, narrower, taller or lower. Switching, moving, resizing and
reset answer with the changed part of the page (htmx).
"""

from collections.abc import Mapping
from typing import TypedDict

from django.contrib.auth.decorators import permission_required
from django.http import HttpRequest, HttpResponse, HttpResponseBadRequest
from django.shortcuts import render
from django.views.decorators.http import require_POST

from lfs.manage.dashboard.tiles import (
    COLUMNS,
    MAX_HEIGHT,
    TILES,
    Tile,
    free_cells,
    get_layout,
    move_tile,
    reset_tiles,
    resize_tile,
    set_low_stock_threshold,
    switch_tiles,
)


class ShownTile(TypedDict):
    """A tile with the data of its snippet, the row and column of its top left cell, the number of columns and rows
    it takes, and which of its edges can be dragged in the customize mode: the side edges over which it can grow,
    and both when it is wider than one column and can shrink; a tile one column wide has no edge at the border of
    the grid. Likewise the top edge, except for a tile one row high in the first row. The bottom edge can always be
    dragged, as the grid grows downward."""

    tile: Tile
    data: Mapping[str, object]
    row: int
    col: int
    width: int
    height: int
    start_edge: bool
    end_edge: bool
    top_edge: bool


class SwitchedTile(TypedDict):
    """A tile in the sidebar of the customize mode and whether the user sees it."""

    tile: Tile
    visible: bool


def _grid(request: HttpRequest, editing: bool) -> dict[str, object]:
    """The context of the grid: the tiles the user sees with their cells (only their data is computed) and, in the
    customize mode, the free cells to drop a tile on and the most rows a tile can take."""
    layout = get_layout(request.user)
    tiles: list[ShownTile] = [
        {
            "tile": p.tile,
            "data": p.tile.get_data(request),
            "row": p.row,
            "col": p.col,
            "width": p.width,
            "height": p.height,
            "start_edge": p.col > 0 or p.width > 1,
            "end_edge": p.col + p.width < COLUMNS or p.width > 1,
            "top_edge": p.row > 0 or p.height > 1,
        }
        for p in layout
    ]
    context: dict[str, object] = {"tiles": tiles, "editing": editing}
    if editing:
        context["free_cells"] = free_cells(layout)
        context["max_height"] = MAX_HEIGHT
    return context


def _switches(request: HttpRequest) -> list[SwitchedTile]:
    """Every tile in the order of ``TILES``, and whether the user sees it."""
    shown = {placement.tile for placement in get_layout(request.user)}
    return [{"tile": tile, "visible": tile in shown} for tile in TILES]


def _render_customize(request: HttpRequest, opening: bool = False) -> HttpResponse:
    """The dashboard in the customize mode: the grid with draggable tiles and free cells, and the sidebar with the
    switches. The sidebar slides in when the mode is ``opening``."""
    context = {**_grid(request, editing=True), "switches": _switches(request), "opening": opening}
    return render(request, "manage/dashboard/tiles.html", context)


def _render_grid(request: HttpRequest) -> HttpResponse:
    return render(request, "manage/dashboard/grid.html", _grid(request, editing=True))


@permission_required("core.manage_shop")
def dashboard(request: HttpRequest, template_name: str = "manage/dashboard/dashboard.html") -> HttpResponse:
    """Shows the dashboard with the user's layout. The figures come from ``lfs.manage.dashboard.services``."""
    return render(request, template_name, _grid(request, editing=False))


@permission_required("core.manage_shop")
def customize(request: HttpRequest) -> HttpResponse:
    """GET shows the dashboard in the customize mode (computing only the shown tiles).

    POST shows the user exactly the posted ``tiles`` keys (see ``switch_tiles``) and returns the grid of the
    customize mode. An unknown key is refused with 400 and nothing is stored.
    """
    if request.method == "POST":
        try:
            switch_tiles(request.user, request.POST.getlist("tiles"))
        except ValueError:
            return HttpResponseBadRequest("Unknown dashboard tile")
        return _render_grid(request)
    return _render_customize(request, opening=True)


@permission_required("core.manage_shop")
@require_POST
def move(request: HttpRequest) -> HttpResponse:
    """Moves the posted ``tile`` to the cell ``row``, ``col`` (see ``move_tile``) and returns the grid of the
    customize mode. An unknown or hidden tile, or a cell outside the grid, is refused with 400."""
    try:
        move_tile(request.user, request.POST.get("tile", ""), int(request.POST["row"]), int(request.POST["col"]))
    except (KeyError, ValueError):
        return HttpResponseBadRequest("Invalid move of a dashboard tile")
    return _render_grid(request)


@permission_required("core.manage_shop")
@require_POST
def resize(request: HttpRequest) -> HttpResponse:
    """Lets the posted ``tile`` take ``width`` columns from the column ``col`` and ``height`` rows, from the row
    ``row`` when posted (the top edge) or else from its own (see ``resize_tile``), and returns the grid of the
    customize mode. A tile the user does not see, cells outside the grid or a height that is not 1 to ``MAX_HEIGHT``
    are refused with 400."""
    try:
        resize_tile(
            request.user,
            request.POST.get("tile", ""),
            int(request.POST["col"]),
            int(request.POST["width"]),
            int(request.POST["height"]),
            int(request.POST["row"]) if "row" in request.POST else None,
        )
    except (KeyError, ValueError):
        return HttpResponseBadRequest("Invalid resize of a dashboard tile")
    return _render_grid(request)


@permission_required("core.manage_shop")
@require_POST
def low_stock(request: HttpRequest) -> HttpResponse:
    """Sets the posted ``threshold`` of the tile "Low stock" for the user (see ``set_low_stock_threshold``) and
    returns the tile. A threshold that is not a number from 1 to ``MAX_LOW_STOCK_THRESHOLD``, or a tile the user does not see, is refused
    with 400."""
    try:
        set_low_stock_threshold(request.user, int(request.POST["threshold"]))
    except (KeyError, ValueError):
        return HttpResponseBadRequest("Invalid low stock threshold")
    tile = next(tile for tile in TILES if tile.key == "low-stock")
    return render(request, tile.template, {"tile": tile, "data": tile.get_data(request)})


@permission_required("core.manage_shop")
@require_POST
def reset(request: HttpRequest) -> HttpResponse:
    """Restores the default tiles for the user and returns the dashboard, still in the customize mode."""
    reset_tiles(request.user)
    return _render_customize(request)
