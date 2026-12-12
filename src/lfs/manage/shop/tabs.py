"""Tabs that add-ons add to the shop management page.

An add-on registers its tab in its ``AppConfig.ready()`` and provides the view (a ``ShopTabMixin`` view with
``tab_name`` set to the tab's key) and the template with the tab's content::

    register_shop_tab(ShopTab(
        key="gtm",
        label=_("Google Tag Manager"),
        view=GTMSettingsView.as_view(),
        template="lfs_gtm/manage/tab.html",
    ))

django-lfs serves the view under ``manage/shop/tabs/<key>/`` (URL name ``lfs_manage_shop_tab``, with the argument
``key``) and checks the ``core.manage_shop`` permission first, so the shop does not include any URLs of the add-on
for the tab. The shop page lists the registered tabs after its own ones, in the order they were registered.
"""

from dataclasses import dataclass
from typing import Callable

from django.http import HttpResponse
from django.utils.functional import Promise


@dataclass(frozen=True, kw_only=True)
class ShopTab:
    """A tab of an add-on on the shop management page.

    ``view`` is called with the request only; ``template`` is included in ``manage/shop/shop.html`` while the tab
    is active.
    """

    key: str
    label: str | Promise
    view: Callable[..., HttpResponse]
    template: str


_tabs: dict[str, ShopTab] = {}


def register_shop_tab(tab: ShopTab) -> None:
    """Add ``tab`` to the shop management page; a tab with the same key is replaced."""
    _tabs[tab.key] = tab


def unregister_shop_tab(key: str) -> None:
    """Remove the tab with ``key``; does nothing if there is none."""
    _tabs.pop(key, None)


def shop_tabs() -> list[ShopTab]:
    """Return the registered tabs in the order they were registered."""
    return list(_tabs.values())


def get_shop_tab(key: str | None) -> ShopTab | None:
    """Return the registered tab with ``key``, or None."""
    return _tabs.get(key) if key else None
