"""The start page of the management: what the shop manager has to do and how the shop is going.

Each user chooses which tiles they see and in which order (``lfs.manage.dashboard.tiles``). The customize mode and
saving work through htmx: they return the part of the page with the tiles (``#dashboard``), not the whole page.
"""

from collections.abc import Mapping
from typing import TypedDict

from django.contrib.auth.decorators import permission_required
from django.http import HttpRequest, HttpResponse, HttpResponseBadRequest
from django.shortcuts import render
from django.utils.functional import Promise
from django.views.decorators.http import require_POST

from lfs.manage.dashboard.tiles import SECTIONS, TILES, Tile, get_visible_tiles, reset_tiles, save_visible_tiles


class ShownTile(TypedDict):
    """A tile with the data of its snippet and whether the user sees it (in the customize mode hidden tiles are
    shown too)."""

    tile: Tile
    data: Mapping[str, object]
    visible: bool


class ShownSection(TypedDict):
    """A section of the dashboard with its heading and its tiles."""

    key: str
    title: Promise
    tiles: list[ShownTile]


def _sections(request: HttpRequest, editing: bool = False) -> list[ShownSection]:
    """The sections with the tiles the user sees, in their order; only their data is computed. ``editing`` adds the
    hidden tiles after the visible ones of each section, so they can be switched on."""
    visible = get_visible_tiles(request.user)
    shown = [(tile, True) for tile in visible]
    if editing:
        shown += [(tile, False) for tile in TILES if tile not in visible]
    return [
        {
            "key": key,
            "title": title,
            "tiles": [
                {"tile": tile, "data": tile.get_data(request), "visible": is_visible}
                for tile, is_visible in shown
                if tile.section == key
            ],
        }
        for key, title in SECTIONS
    ]


def _render_tiles(request: HttpRequest, editing: bool = False) -> HttpResponse:
    return render(request, "manage/dashboard/tiles.html", {"sections": _sections(request, editing), "editing": editing})


@permission_required("core.manage_shop")
def dashboard(request: HttpRequest, template_name: str = "manage/dashboard/dashboard.html") -> HttpResponse:
    """Shows the dashboard with the tiles the user chose. The figures come from ``lfs.manage.dashboard.services``."""
    return render(request, template_name, {"sections": _sections(request), "editing": False})


@permission_required("core.manage_shop")
def customize(request: HttpRequest) -> HttpResponse:
    """GET shows the customize mode: the dashboard with every tile, each with a switch and a drag handle; hidden
    tiles follow the visible ones of their section.

    POST stores the posted ``tiles`` keys as the user's visible tiles in their order and returns the dashboard's
    tiles. An unknown key is refused with 400 and nothing is stored.
    """
    if request.method == "POST":
        try:
            save_visible_tiles(request.user, request.POST.getlist("tiles"))
        except ValueError:
            return HttpResponseBadRequest("Unknown dashboard tile")
        return _render_tiles(request)
    return _render_tiles(request, editing=True)


@permission_required("core.manage_shop")
@require_POST
def reset(request: HttpRequest) -> HttpResponse:
    """Restores the default tiles for the user and returns the dashboard's tiles."""
    reset_tiles(request.user)
    return _render_tiles(request)
