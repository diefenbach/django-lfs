"""Tabs that add-ons add to the product management page.

An add-on registers its tab in its ``AppConfig.ready()`` and provides the view (a ``ProductTabMixin`` view with
``tab_name`` set to the tab's key) and the template with the tab's content::

    register_product_tab(ProductTab(
        key="bulk_prices",
        label=_("Bulk prices"),
        view=ProductBulkPricesView.as_view(),
        template="lfs_bulk_prices/manage/tab.html",
        show=lambda request, product: isinstance(product.get_price_calculator(request), BulkPricesCalculator),
    ))

django-lfs serves the view under ``manage/product/<id>/tabs/<key>/`` (URL name ``lfs_manage_product_tab``, with the
arguments ``id`` and ``key``) and checks the ``core.manage_shop`` permission first, so the shop does not include any
URLs of the add-on for the tab.

Before django-lfs 1.7 a tab named the add-on's own URL (``url_name=``, reversed with the product's id) instead of
its view. That still works but is deprecated and will be removed in django-lfs 2.0.
"""

import warnings
from dataclasses import dataclass
from typing import Callable

from django.http import HttpRequest, HttpResponse
from django.utils.functional import Promise

from lfs.catalog.models import Product


def _always(request: HttpRequest, product: Product) -> bool:
    """Show the tab for every product."""
    return True


@dataclass(frozen=True, kw_only=True)
class ProductTab:
    """A tab of an add-on on the product management page.

    ``view`` is called with the request and the product's id as keyword argument ``id``; ``show`` decides per
    product whether the tab is listed. ``url_name`` (deprecated) names a URL of the add-on instead, reversed with
    the product's id. Raises ValueError unless exactly one of ``view`` and ``url_name`` is given.
    """

    key: str
    label: str | Promise
    template: str
    view: Callable[..., HttpResponse] | None = None
    url_name: str | None = None
    show: Callable[[HttpRequest, Product], bool] = _always

    def __post_init__(self) -> None:
        if (self.view is None) == (self.url_name is None):
            raise ValueError(f"Product tab {self.key!r} needs exactly one of view= and url_name=.")


_tabs: dict[str, ProductTab] = {}


def register_product_tab(tab: ProductTab) -> None:
    """Add ``tab`` to the product management page; a tab with the same key is replaced.

    Emits a DeprecationWarning for a tab registered with ``url_name``.
    """
    if tab.url_name is not None:
        warnings.warn(
            f"Product tab {tab.key!r} is registered with url_name=, which will be removed in django-lfs 2.0; "
            "pass the tab's view as view= instead.",
            DeprecationWarning,
            stacklevel=2,
        )
    _tabs[tab.key] = tab


def unregister_product_tab(key: str) -> None:
    """Remove the tab with ``key``; does nothing if there is none."""
    _tabs.pop(key, None)


def product_tabs() -> list[ProductTab]:
    """Return the registered tabs in the order they were registered."""
    return list(_tabs.values())


def get_product_tab(key: str | None) -> ProductTab | None:
    """Return the registered tab with ``key``, or None."""
    return _tabs.get(key) if key else None
