from typing import Dict, List, Tuple, Any, Optional, TypedDict

from django.apps import apps
from django.contrib import messages
from django.contrib.auth.mixins import PermissionRequiredMixin
from django.http import Http404, HttpRequest, HttpResponse, HttpResponseRedirect, QueryDict
from django.urls import reverse
from django.utils.translation import pgettext_lazy
from django.views.generic import UpdateView, TemplateView, View

import lfs.core.utils
from lfs.catalog.models import Unit
from lfs.catalog.units import UnitRow, UnitsError, save_units
from lfs.core.models import Shop
from lfs.core.signals import shop_changed
from lfs.core.utils import import_symbol
from lfs.manage.forms import seo_form
from lfs.manage.portlets.views import PortletsInlineView
from lfs.manage.shop.forms import ShopDataForm, ShopDefaultValuesForm
from lfs.manage.shop.tabs import get_shop_tab, shop_tabs
from lfs.manage.templatetags.lfs_manage_tags import tab_label
from lfs.order_numbers.forms import CounterChanged
from lfs.settings import lfs_setting


class ShopTabMixin:
    """Mixin for tab navigation in Shop views.

    Add-on tab views (lfs.manage.shop.tabs) use it too, with ``tab_name`` set to their tab's key; the registered tab
    is then in the context as ``addon_tab``, so ``manage/shop/shop.html`` includes its template.
    """

    template_name = "manage/shop/shop.html"
    tab_name: Optional[str] = None

    def get_shop(self) -> Shop:
        """Gets the Shop object."""
        return lfs.core.utils.get_default_shop()

    def get_context_data(self, **kwargs) -> Dict[str, Any]:
        """Extends context with tab navigation and Shop."""
        ctx = super().get_context_data(**kwargs)
        shop = getattr(self, "object", None) or self.get_shop()

        ctx.update(
            {
                "shop": shop,
                "active_tab": self.tab_name,
                "tabs": self._get_tabs(shop),
                "addon_tab": get_shop_tab(self.tab_name),
            }
        )
        return ctx

    def _get_tabs(self, shop: Shop) -> List[Tuple[str, str, str]]:
        """Return the shop's tabs as (key, label, url): the built-in tabs, then those registered by add-ons."""
        keys = ["data", "default_values", "order_numbers", "seo", "portlets", "units"]
        if apps.is_installed("lfs_carousel"):
            keys.append("carousel")
        tabs = [(key, tab_label(key), reverse(f"lfs_manage_shop_{key}")) for key in keys]
        tabs += [
            (tab.key, str(tab.label), reverse("lfs_manage_shop_tab", kwargs={"key": tab.key})) for tab in shop_tabs()
        ]
        return tabs


class ShopAddonTabView(PermissionRequiredMixin, View):
    """Serves the shop tab an add-on registered under ``key`` by handing the request to the tab's view.

    The ``core.manage_shop`` permission is checked before the tab is looked up, so a visitor without it learns nothing
    about the registered tabs. Raises Http404 if no tab is registered under ``key``.
    """

    permission_required = "core.manage_shop"

    def dispatch(self, request: HttpRequest, *args, **kwargs) -> HttpResponse:
        """Check the permission, then call the tab's view with the request."""
        if not self.has_permission():
            return self.handle_no_permission()
        tab = get_shop_tab(kwargs["key"])
        if tab is None:
            raise Http404("No such shop tab.")
        return tab.view(request)


class ShopDataView(PermissionRequiredMixin, ShopTabMixin, UpdateView):
    """View for data tab of Shop."""

    model = Shop
    form_class = ShopDataForm
    tab_name = "data"
    help_anchor = "preferences-shop"
    permission_required = "core.manage_shop"

    def get_object(self, queryset=None):
        """Returns the default shop."""
        return self.get_shop()

    def get_success_url(self) -> str:
        """Stays on the data tab after successful save."""
        return reverse("lfs_manage_shop_data")

    def form_valid(self, form):
        """Saves and shows success message."""
        # Handle image deletion if checkbox is checked

        response = super().form_valid(form)
        shop_changed.send(self.object)
        messages.success(self.request, pgettext_lazy("manage", "Shop data has been saved."))
        return response


class ShopDefaultValuesView(PermissionRequiredMixin, ShopTabMixin, UpdateView):
    """View for default values tab of Shop."""

    model = Shop
    form_class = ShopDefaultValuesForm
    tab_name = "default_values"
    help_anchor = "preferences-default-values"
    permission_required = "core.manage_shop"

    def get_object(self, queryset=None):
        """Returns the default shop."""
        return self.get_shop()

    def get_success_url(self) -> str:
        """Stays on the default values tab after successful save."""
        return reverse("lfs_manage_shop_default_values")

    def form_valid(self, form):
        """Saves and shows success message."""
        response = super().form_valid(form)
        shop_changed.send(self.object)
        messages.success(self.request, pgettext_lazy("manage", "Shop default values have been saved."))
        return response


class ShopOrderNumbersView(PermissionRequiredMixin, ShopTabMixin, TemplateView):
    """View for order numbers tab of Shop."""

    tab_name = "order_numbers"
    help_anchor = "preferences-order-numbers"
    permission_required = "core.manage_shop"

    def get_context_data(self, **kwargs) -> Dict[str, Any]:
        """Extends context with order numbers form."""
        ctx = super().get_context_data(**kwargs)
        ong = import_symbol(lfs_setting("LFS_ORDER_NUMBER_GENERATOR"))
        try:
            order_number = ong.objects.get(id="order_number")
        except ong.DoesNotExist:
            order_number = ong.objects.create(id="order_number")

        ctx["order_numbers_form"] = kwargs.get("order_numbers_form") or order_number.get_form(instance=order_number)
        return ctx

    def post(self, request: HttpRequest, *args, **kwargs) -> HttpResponse:
        """Saves the order numbers form, or shows it again with its errors.

        If an order took a number after the page was loaded, the default generator's form saves nothing and the
        manager is asked to check the number again.
        """
        shop = self.get_shop()

        ong = import_symbol(lfs_setting("LFS_ORDER_NUMBER_GENERATOR"))
        order_number = ong.objects.get(id="order_number")
        form = order_number.get_form(instance=order_number, data=request.POST)

        if not form.is_valid():
            messages.error(request, pgettext_lazy("manage", "Please correct the indicated errors."))
            return self.render_to_response(self.get_context_data(order_numbers_form=form))

        try:
            form.save()
        except CounterChanged:
            messages.error(
                request,
                pgettext_lazy(
                    "manage",
                    "The last order number has changed in the meantime, so nothing was saved. "
                    "Please check it and save again.",
                ),
            )
        else:
            shop_changed.send(shop)
            messages.success(request, pgettext_lazy("manage", "Order numbers have been saved."))
        return HttpResponseRedirect(reverse("lfs_manage_shop_order_numbers"))


class ShopSEOTabView(PermissionRequiredMixin, ShopTabMixin, UpdateView):
    """View for SEO tab of Shop."""

    model = Shop
    form_class = seo_form(Shop)
    tab_name = "seo"
    help_anchor = "preferences-seo"
    permission_required = "core.manage_shop"

    def get_object(self, queryset=None):
        """Returns the default shop."""
        return self.get_shop()

    def get_success_url(self) -> str:
        """Stays on the SEO tab after successful save."""
        return reverse("lfs_manage_shop_seo")

    def form_valid(self, form):
        """Saves and shows success message."""
        response = super().form_valid(form)
        shop_changed.send(self.object)
        messages.success(self.request, pgettext_lazy("manage", "SEO data has been saved."))
        return response


class ShopPortletsView(PermissionRequiredMixin, ShopTabMixin, TemplateView):
    """View for portlets tab of Shop."""

    tab_name = "portlets"
    help_anchor = "preferences-portlets"
    permission_required = "core.manage_shop"

    def get_context_data(self, **kwargs) -> Dict[str, Any]:
        """Extends context with portlets."""
        ctx = super().get_context_data(**kwargs)
        shop = self.get_shop()
        ctx["portlets"] = PortletsInlineView().get(self.request, shop)
        return ctx


class UnitRowContext(TypedDict):
    """A unit as the Units tab shows it: a stored one (``id``) or a new one staged before saving (``id`` None)."""

    id: Optional[int]
    name: str
    removed: bool


class ShopUnitsView(PermissionRequiredMixin, ShopTabMixin, TemplateView):
    """The Units tab of the shop: the list of units the product forms offer for a product's four unit fields.

    The manager adds, renames, reorders and marks units for removal on the page; one save stores all of it
    (``lfs.catalog.units.save_units``, which also renames the units in the products). The form sends the rows in the
    order shown as ``item`` (a unit's id, or ``new``), the names of stored units as ``name-<id>``, the names of new ones
    as ``new_name`` (in order), and ``delete-<id>`` for a unit to remove. A refused save shows the rows as sent with the
    reason; nothing is stored then.
    """

    tab_name = "units"
    help_anchor = "preferences-units"
    permission_required = "core.manage_shop"

    def get_context_data(self, **kwargs) -> Dict[str, Any]:
        """Extends context with the rows of units, as stored or as sent with a refused save (``rows``)."""
        ctx = super().get_context_data(**kwargs)
        ctx.setdefault(
            "unit_rows",
            [{"id": unit.pk, "name": unit.name, "removed": False} for unit in Unit.objects.all()],
        )
        return ctx

    def post(self, request: HttpRequest, *args, **kwargs) -> HttpResponse:
        """Saves the units as sent and goes back to the tab, or shows the tab again with the reason it was refused."""
        try:
            save_units(_sent_unit_rows(request.POST))
        except UnitsError as error:
            ctx = self.get_context_data(unit_rows=_unit_rows_as_sent(request.POST), units_error=str(error))
            return self.render_to_response(ctx)
        messages.success(request, pgettext_lazy("manage", "Units have been saved."))
        return HttpResponseRedirect(reverse("lfs_manage_shop_units"))


def _sent_unit_rows(data: QueryDict) -> List[UnitRow]:
    """The units as the Units tab sent them: the rows in order (``item``), then the units to remove (``delete-<id>``;
    sortable-items.js disables the other fields of their rows). Raises ``UnitsError`` if an ``item`` is neither
    ``new`` nor an id, or more units are new than names were sent for them."""
    new_names = iter(data.getlist("new_name"))
    rows = []
    for item in data.getlist("item"):
        if item == "new":
            name = next(new_names, None)
            if name is None:
                raise UnitsError(pgettext_lazy("manage", "Unknown unit."))
            rows.append(UnitRow(id=None, name=name))
        elif item.isdigit():
            rows.append(UnitRow(id=int(item), name=data.get(f"name-{item}", "")))
        else:
            raise UnitsError(pgettext_lazy("manage", "Unknown unit."))
    return rows + [UnitRow(id=unit_id, name="", remove=True) for unit_id in _removed_unit_ids(data)]


def _removed_unit_ids(data: QueryDict) -> List[int]:
    """The ids of the units the Units tab marked for removal (``delete-<id>``)."""
    keys = [key.removeprefix("delete-") for key in data if key.startswith("delete-")]
    return [int(key) for key in keys if key.isdigit()]


def _unit_rows_as_sent(data: QueryDict) -> List[UnitRowContext]:
    """The rows to show again after a refused save: the stored units and the new ones in the order sent, with the
    names as typed, then the units marked for removal. Items that are no unit are left out."""
    stored = {unit.pk: unit.name for unit in Unit.objects.all()}
    new_names = iter(data.getlist("new_name"))
    rows: List[UnitRowContext] = []
    for item in data.getlist("item"):
        if item == "new":
            rows.append({"id": None, "name": next(new_names, ""), "removed": False})
        elif item.isdigit() and int(item) in stored:
            rows.append({"id": int(item), "name": data.get(f"name-{item}", stored[int(item)]), "removed": False})
    for unit_id in _removed_unit_ids(data):
        if unit_id in stored:
            rows.append({"id": unit_id, "name": stored[unit_id], "removed": True})
    return rows


class ShopCarouselView(PermissionRequiredMixin, ShopTabMixin, TemplateView):
    """View for carousel tab of Shop; 404 unless the optional lfs_carousel add-on is installed."""

    tab_name = "carousel"
    help_anchor = None  # the docs have no section for this tab
    permission_required = "core.manage_shop"

    def get(self, request: HttpRequest, *args, **kwargs) -> HttpResponse:
        """Renders the tab, or raises Http404 when lfs_carousel is not installed."""
        if not apps.is_installed("lfs_carousel"):
            raise Http404
        return super().get(request, *args, **kwargs)

    def get_context_data(self, **kwargs) -> Dict[str, Any]:
        """Extends context with carousel management."""
        ctx = super().get_context_data(**kwargs)
        return ctx
