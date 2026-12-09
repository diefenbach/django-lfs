from typing import Dict, List, Tuple, Any, Optional

from django.apps import apps
from django.contrib import messages
from django.contrib.auth.mixins import PermissionRequiredMixin
from django.http import Http404, HttpRequest, HttpResponse, HttpResponseRedirect
from django.urls import reverse
from django.utils.translation import gettext_lazy as _
from django.views.generic import UpdateView, TemplateView, View

import lfs.core.utils
from lfs.core.models import Shop
from lfs.core.signals import shop_changed
from lfs.core.utils import import_symbol
from lfs.manage.portlets.views import PortletsInlineView
from lfs.manage.shop.forms import ShopDataForm, ShopDefaultValuesForm
from lfs.manage.shop.tabs import get_shop_tab, shop_tabs
from lfs.manage.templatetags.lfs_manage_tags import tab_label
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
        keys = ["data", "default_values", "order_numbers", "seo", "portlets"]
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
        messages.success(self.request, _("Shop data has been saved."))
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
        messages.success(self.request, _("Shop default values have been saved."))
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

        form = order_number.get_form(instance=order_number)
        ctx["order_numbers_form"] = form
        return ctx

    def post(self, request: HttpRequest, *args, **kwargs) -> HttpResponse:
        """Handles order numbers form submission."""
        shop = self.get_shop()

        ong = import_symbol(lfs_setting("LFS_ORDER_NUMBER_GENERATOR"))
        order_number = ong.objects.get(id="order_number")
        form = order_number.get_form(instance=order_number, data=request.POST)

        if form.is_valid():
            form.save()
            shop_changed.send(shop)
            messages.success(request, _("Order numbers have been saved."))
        else:
            messages.error(request, _("Please correct the indicated errors."))

        return HttpResponseRedirect(reverse("lfs_manage_shop_order_numbers"))


class ShopSEOTabView(PermissionRequiredMixin, ShopTabMixin, UpdateView):
    """View for SEO tab of Shop."""

    model = Shop
    fields = ["meta_title", "meta_description", "meta_keywords"]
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
        messages.success(self.request, _("SEO data has been saved."))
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
