"""The tiles of the management dashboard and which of them a user sees.

Every tile is an entry of ``TILES``: a stable key (stored in the user's ``DashboardSettings``), a title, the section
it belongs to, a template snippet and a function that returns the data of the snippet. The dashboard computes the
data only for the tiles a user sees. A user without settings sees the tiles with ``default=True`` in the order of
``TILES``.
"""

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from typing import Literal

from django.contrib.auth.models import AbstractBaseUser, AnonymousUser
from django.http import HttpRequest
from django.utils.functional import Promise
from django.utils.translation import gettext_lazy as _

from lfs.manage.dashboard import services
from lfs.manage.models import DashboardSettings

Section = Literal["todo", "status"]

# The sections of the dashboard and their headings, in the order they are shown.
SECTIONS: list[tuple[Section, Promise]] = [
    ("todo", _("To do")),
    ("status", _("How it is going")),
]


@dataclass(frozen=True)
class Tile:
    """A tile of the dashboard.

    ``key`` is stored per user and must never change. ``template`` is rendered with ``tile`` (this tile) and
    ``data`` (what ``get_data`` returns for the current request). ``default`` tiles are shown to users who never
    customized their dashboard.
    """

    key: str
    title: str | Promise
    section: Section
    template: str
    get_data: Callable[[HttpRequest], Mapping[str, object]]
    default: bool = False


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


def _top_products(request: HttpRequest) -> Mapping[str, object]:
    return {"products": services.get_top_products()}


def _new_customers(request: HttpRequest) -> Mapping[str, object]:
    return {"count": services.get_new_customers()}


_SNIPPETS = "manage/dashboard/tiles/"

# All tiles, in their default order. A plain list, so tiles can be added from elsewhere later.
TILES: list[Tile] = [
    Tile("open-orders", _("Open orders"), "todo", _SNIPPETS + "open_orders.html", _open_orders, default=True),
    Tile(
        "reviews-to-moderate",
        _("Reviews to moderate"),
        "todo",
        _SNIPPETS + "reviews_to_moderate.html",
        _reviews_to_moderate,
        default=True,
    ),
    Tile("out-of-stock", _("Out of stock"), "todo", _SNIPPETS + "out_of_stock.html", _out_of_stock, default=True),
    Tile(
        "due-rating-mails",
        _("Due rating mails"),
        "todo",
        _SNIPPETS + "due_rating_mails.html",
        _due_rating_mails,
        default=True,
    ),
    Tile("revenue-today", _("Revenue today"), "status", _SNIPPETS + "revenue.html", _revenue_today, default=True),
    Tile("revenue-month", _("Revenue this month"), "status", _SNIPPETS + "revenue.html", _revenue_month, default=True),
    Tile("revenue-year", _("Revenue this year"), "status", _SNIPPETS + "revenue.html", _revenue_year, default=True),
    Tile(
        "average-order-value",
        _("Average order value this year"),
        "status",
        _SNIPPETS + "average_order_value.html",
        _average_order_value,
        default=True,
    ),
    Tile(
        "revenue-per-day",
        _("Revenue per day of the last 30 days"),
        "status",
        _SNIPPETS + "revenue_per_day.html",
        _revenue_per_day,
        default=True,
    ),
    Tile(
        "revenue-per-month",
        _("Revenue per month against the previous year"),
        "status",
        _SNIPPETS + "revenue_per_month.html",
        _revenue_per_month,
        default=True,
    ),
    Tile("latest-orders", _("Latest orders"), "status", _SNIPPETS + "latest_orders.html", _latest_orders, default=True),
    Tile(
        "top-products",
        _("Top products of the last 30 days"),
        "status",
        _SNIPPETS + "top_products.html",
        _top_products,
        default=True,
    ),
    Tile(
        "new-customers",
        _("New customers of the last 30 days"),
        "status",
        _SNIPPETS + "new_customers.html",
        _new_customers,
    ),
]


def _tiles_by_key() -> dict[str, Tile]:
    return {tile.key: tile for tile in TILES}


def get_visible_tiles(user: AbstractBaseUser | AnonymousUser) -> list[Tile]:
    """Returns the tiles ``user`` sees, in their order: those of the user's settings (unknown keys are ignored), or
    the default tiles without settings."""
    settings = DashboardSettings.objects.filter(user_id=user.pk).first()
    if settings is None:
        return [tile for tile in TILES if tile.default]
    by_key = _tiles_by_key()
    return [by_key[key] for key in settings.tiles if key in by_key]


def _known_keys(keys: Iterable[str]) -> list[str]:
    """``keys`` without repetitions; raises ``ValueError`` for a key that is not in ``TILES``."""
    by_key = _tiles_by_key()
    unique = list(dict.fromkeys(keys))
    unknown = [key for key in unique if key not in by_key]
    if unknown:
        raise ValueError(f"Unknown dashboard tiles: {', '.join(unknown)}")
    return unique


def switch_tiles(user: AbstractBaseUser | AnonymousUser, keys: Iterable[str]) -> None:
    """Shows ``user`` exactly the tiles ``keys``, whatever their order: tiles already shown keep their place, tiles
    switched on are added at the top of their section, in the order of ``TILES``.

    Raises ``ValueError`` for a key that is not in ``TILES``; nothing is stored then.
    """
    on = set(_known_keys(keys))
    current = [tile.key for tile in get_visible_tiles(user)]
    added = [tile.key for tile in TILES if tile.key in on and tile.key not in current]
    _store(user, added + [key for key in current if key in on])


def sort_tiles(user: AbstractBaseUser | AnonymousUser, keys: Iterable[str]) -> None:
    """Puts the tiles ``user`` sees into the order of ``keys``. Shown tiles that ``keys`` leaves out (such as one
    whose condition hid it on the page) keep their place; keys of tiles the user does not see are ignored, so
    sorting never switches a tile on.

    Raises ``ValueError`` for a key that is not in ``TILES``; nothing is stored then.
    """
    current = [tile.key for tile in get_visible_tiles(user)]
    moved = [key for key in _known_keys(keys) if key in current]
    # The moved tiles take the places they had among themselves, in their new order.
    new_order = iter(moved)
    _store(user, [next(new_order) if key in moved else key for key in current])


def _store(user: AbstractBaseUser | AnonymousUser, keys: list[str]) -> None:
    DashboardSettings.objects.update_or_create(user_id=user.pk, defaults={"tiles": keys})


def reset_tiles(user: AbstractBaseUser | AnonymousUser) -> None:
    """Deletes the settings of ``user``, who sees the default tiles again."""
    DashboardSettings.objects.filter(user_id=user.pk).delete()
