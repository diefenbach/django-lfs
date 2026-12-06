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
    """A tile with the data of its snippet."""

    tile: Tile
    data: Mapping[str, object]


class ShownSection(TypedDict):
    """A section of the dashboard with its heading and the tiles shown in it."""

    key: str
    title: Promise
    tiles: list[ShownTile]


class EditedTile(TypedDict):
    """A tile in the customize mode and whether the user sees it."""

    tile: Tile
    visible: bool


class EditedSection(TypedDict):
    """A section in the customize mode with all its tiles: the visible ones first, in their order."""

    key: str
    title: Promise
    tiles: list[EditedTile]


def _sections(request: HttpRequest) -> list[ShownSection]:
    """The sections with the tiles the user sees; only their data is computed."""
    visible = get_visible_tiles(request.user)
    return [
        {
            "key": key,
            "title": title,
            "tiles": [{"tile": tile, "data": tile.get_data(request)} for tile in visible if tile.section == key],
        }
        for key, title in SECTIONS
    ]


def _render_tiles(request: HttpRequest) -> HttpResponse:
    return render(request, "manage/dashboard/tiles.html", {"sections": _sections(request)})


@permission_required("core.manage_shop")
def dashboard(request: HttpRequest, template_name: str = "manage/dashboard/dashboard.html") -> HttpResponse:
    """Shows the dashboard with the tiles the user chose. The figures come from ``lfs.manage.dashboard.services``."""
    return render(request, template_name, {"sections": _sections(request)})


@permission_required("core.manage_shop")
def customize(request: HttpRequest) -> HttpResponse:
    """GET shows the customize mode: every tile with a switch and a drag handle, computing no tile.

    POST stores the posted ``tiles`` keys as the user's visible tiles in their order and returns the dashboard's
    tiles. An unknown key is refused with 400 and nothing is stored.
    """
    if request.method == "POST":
        try:
            save_visible_tiles(request.user, request.POST.getlist("tiles"))
        except ValueError:
            return HttpResponseBadRequest("Unknown dashboard tile")
        return _render_tiles(request)

    visible = get_visible_tiles(request.user)
    hidden = [tile for tile in TILES if tile not in visible]
    sections: list[EditedSection] = [
        {
            "key": key,
            "title": title,
            "tiles": [{"tile": tile, "visible": True} for tile in visible if tile.section == key]
            + [{"tile": tile, "visible": False} for tile in hidden if tile.section == key],
        }
        for key, title in SECTIONS
    ]
    return render(request, "manage/dashboard/customize.html", {"sections": sections})


@permission_required("core.manage_shop")
@require_POST
def reset(request: HttpRequest) -> HttpResponse:
    """Restores the default tiles for the user and returns the dashboard's tiles."""
    reset_tiles(request.user)
    return _render_tiles(request)
