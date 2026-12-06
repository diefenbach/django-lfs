"""The start page of the management: what the shop manager has to do and how the shop is going.

Each user lays out their dashboard on a grid (``lfs.manage.dashboard.tiles``). Customize switches the dashboard into
the customize mode: a sidebar with a switch for every tile, and the tiles, draggable anywhere, over the free cells they
can be dropped on, and a menu to choose the width of each tile. Switching, moving, resizing and reset answer with the changed part of the page (htmx).
"""

from collections.abc import Mapping
from typing import TypedDict

from django.contrib.auth.decorators import permission_required
from django.http import HttpRequest, HttpResponse, HttpResponseBadRequest
from django.shortcuts import render
from django.views.decorators.http import require_POST

from lfs.manage.dashboard.tiles import (
    COLUMNS,
    TILES,
    Tile,
    free_cells,
    get_layout,
    move_tile,
    reset_tiles,
    resize_tile,
    switch_tiles,
)


class ShownTile(TypedDict):
    """A tile with the data of its snippet, the row and column of its first cell and the number of cells it
    takes in its row."""

    tile: Tile
    data: Mapping[str, object]
    row: int
    col: int
    width: int


class SwitchedTile(TypedDict):
    """A tile in the sidebar of the customize mode and whether the user sees it."""

    tile: Tile
    visible: bool


def _grid(request: HttpRequest, editing: bool) -> dict[str, object]:
    """The context of the grid: the tiles the user sees with their cells (only their data is computed) and, in the
    customize mode, the free cells to drop a tile on and the widths a tile can have."""
    layout = get_layout(request.user)
    tiles: list[ShownTile] = [
        {"tile": p.tile, "data": p.tile.get_data(request), "row": p.row, "col": p.col, "width": p.width} for p in layout
    ]
    context: dict[str, object] = {"tiles": tiles, "editing": editing}
    if editing:
        context["free_cells"] = free_cells(layout)
        context["widths"] = range(1, COLUMNS + 1)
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
    """Gives the posted ``tile`` the posted ``width`` (see ``resize_tile``) and returns the grid of the customize
    mode. A tile the user does not see, or a width that is not 1 to 4, is refused with 400."""
    try:
        resize_tile(request.user, request.POST.get("tile", ""), int(request.POST["width"]))
    except (KeyError, ValueError):
        return HttpResponseBadRequest("Invalid resize of a dashboard tile")
    return _render_grid(request)


@permission_required("core.manage_shop")
@require_POST
def reset(request: HttpRequest) -> HttpResponse:
    """Restores the default tiles for the user and returns the dashboard, still in the customize mode."""
    reset_tiles(request.user)
    return _render_customize(request)
