"""The start page of the management: what the shop manager has to do and how the shop is going.

Each user chooses which tiles they see and in which order (``lfs.manage.dashboard.tiles``). Customize switches the
dashboard into the customize mode: a sidebar with a switch for every tile, and the tiles with drag handles. Switching
a tile and reset answer with the changed part of the page (htmx); sorting answers with no content.
"""

from collections.abc import Mapping
from typing import TypedDict

from django.contrib.auth.decorators import permission_required
from django.http import HttpRequest, HttpResponse, HttpResponseBadRequest
from django.shortcuts import render
from django.views.decorators.http import require_POST

from lfs.manage.dashboard.tiles import TILES, Tile, get_visible_tiles, reset_tiles, sort_tiles, switch_tiles


class ShownTile(TypedDict):
    """A tile with the data of its snippet."""

    tile: Tile
    data: Mapping[str, object]


class SwitchedTile(TypedDict):
    """A tile in the sidebar of the customize mode and whether the user sees it."""

    tile: Tile
    visible: bool


def _tiles(request: HttpRequest) -> list[ShownTile]:
    """The tiles the user sees, in their order; only their data is computed."""
    return [{"tile": tile, "data": tile.get_data(request)} for tile in get_visible_tiles(request.user)]


def _switches(request: HttpRequest) -> list[SwitchedTile]:
    """Every tile in the order of ``TILES``, and whether the user sees it."""
    visible = get_visible_tiles(request.user)
    return [{"tile": tile, "visible": tile in visible} for tile in TILES]


def _render_customize(request: HttpRequest, opening: bool = False) -> HttpResponse:
    """The dashboard in the customize mode: the tiles with drag handles and the sidebar with the switches. The
    sidebar slides in when the mode is ``opening``."""
    context = {"tiles": _tiles(request), "switches": _switches(request), "editing": True, "opening": opening}
    return render(request, "manage/dashboard/tiles.html", context)


@permission_required("core.manage_shop")
def dashboard(request: HttpRequest, template_name: str = "manage/dashboard/dashboard.html") -> HttpResponse:
    """Shows the dashboard with the tiles the user chose. The figures come from ``lfs.manage.dashboard.services``."""
    return render(request, template_name, {"tiles": _tiles(request), "editing": False})


@permission_required("core.manage_shop")
def customize(request: HttpRequest) -> HttpResponse:
    """GET shows the dashboard in the customize mode (computing only the shown tiles).

    POST shows the user exactly the posted ``tiles`` keys (see ``switch_tiles``) and returns the tile grid of the
    customize mode with the changed tiles. An unknown key is refused with 400 and nothing is stored.
    """
    if request.method == "POST":
        try:
            switch_tiles(request.user, request.POST.getlist("tiles"))
        except ValueError:
            return HttpResponseBadRequest("Unknown dashboard tile")
        return render(request, "manage/dashboard/grid.html", {"tiles": _tiles(request), "editing": True})
    return _render_customize(request, opening=True)


@permission_required("core.manage_shop")
@require_POST
def sort(request: HttpRequest) -> HttpResponse:
    """Puts the user's tiles into the order of the posted ``tiles`` keys (see ``sort_tiles``); answers 204. An
    unknown key is refused with 400 and nothing is stored."""
    try:
        sort_tiles(request.user, request.POST.getlist("tiles"))
    except ValueError:
        return HttpResponseBadRequest("Unknown dashboard tile")
    return HttpResponse(status=204)


@permission_required("core.manage_shop")
@require_POST
def reset(request: HttpRequest) -> HttpResponse:
    """Restores the default tiles for the user and returns the dashboard, still in the customize mode."""
    reset_tiles(request.user)
    return _render_customize(request)
