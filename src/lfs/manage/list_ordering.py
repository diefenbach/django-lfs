"""The order of the lists of the management, which a manager chooses by clicking a column header.

A click on a header orders the list by that column, ascending; a second click on the same header reverses it. The
choice is kept in the session per list, so the next page, the rows loaded on scroll and the detail pages' sidebars
keep it. Without a choice a list shows the newest entries first. The header is
manage/snippets/sortable_header.html; a list view orders its rows with ``ListOrdering.apply``, and its URL
``…/set-ordering/<column>/`` is a ``SetListOrderingView``.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from django.contrib.auth.mixins import PermissionRequiredMixin
from django.contrib.sessions.backends.base import SessionBase
from django.db.models import QuerySet
from django.urls import reverse
from django.views.generic import RedirectView

# The direction of an ordering as Django writes it: "" ascending, "-" descending.
ASCENDING = ""
DESCENDING = "-"


@dataclass(frozen=True)
class ListOrdering:
    """The columns a list can be ordered by, each with the field it orders by (``columns``), and the column of its
    default order (``default``, descending: the newest first). ``name`` keys the choice in the session."""

    name: str
    columns: Mapping[str, str]
    default: str

    @property
    def _column_key(self) -> str:
        return f"{self.name}-ordering"

    @property
    def _direction_key(self) -> str:
        return f"{self.name}-ordering-order"

    def get(self, session: SessionBase) -> tuple[str, str]:
        """Return the column and the direction (``""`` or ``"-"``) the list is ordered by; the default, descending,
        when the manager has chosen none or a column the list no longer has."""
        column = session.get(self._column_key)
        if column not in self.columns:
            return self.default, DESCENDING
        return column, session.get(self._direction_key, DESCENDING)

    def choose(self, session: SessionBase, column: str) -> None:
        """Order the list by ``column``: ascending, or reversed when it is ordered by it already. An unknown column
        changes nothing, so that a wrong URL cannot break the list for the rest of the session."""
        if column not in self.columns:
            return
        current, direction = self.get(session)
        session[self._direction_key] = DESCENDING if (current, direction) == (column, ASCENDING) else ASCENDING
        session[self._column_key] = column

    def apply(self, items: "QuerySet[Any]", session: SessionBase) -> "QuerySet[Any]":
        """Order ``items`` as chosen; entries that are equal in that column keep the order of their primary key in
        the same direction, so that every page has a stable place in the list."""
        column, direction = self.get(session)
        return items.order_by(f"{direction}{self.columns[column]}", f"{direction}pk")

    def context(self, session: SessionBase) -> dict[str, str]:
        """The variables the headers need: ``ordering`` (the column) and ``ordering_order`` (the direction)."""
        column, direction = self.get(session)
        return {"ordering": column, "ordering_order": direction}


class SetListOrderingView(PermissionRequiredMixin, RedirectView):
    """Orders a list by the column of the URL (``ordering``) and returns to the list (``list_url_name``)."""

    permission_required = "core.manage_shop"
    list_ordering: ListOrdering
    list_url_name: str

    def get_redirect_url(self, *args: Any, **kwargs: Any) -> str:
        """Store the choice, then the list's URL."""
        self.list_ordering.choose(self.request.session, kwargs["ordering"])
        return reverse(self.list_url_name)
