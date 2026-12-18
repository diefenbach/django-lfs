from typing import Dict, List, Tuple, Any, Optional
from urllib.parse import urlencode

from django.contrib import messages
from django.contrib.auth.mixins import PermissionRequiredMixin
from django.contrib.messages.views import SuccessMessageMixin
from django.http import HttpRequest, HttpResponse, HttpResponseBadRequest, HttpResponseRedirect, JsonResponse
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.utils.translation import pgettext_lazy
from django.views.generic import UpdateView, CreateView, DeleteView, RedirectView, TemplateView, View

from lfs.caching.utils import lfs_get_object_or_404
from lfs.manage.mixins import DirectDeleteMixin, HtmxRedirectMixin
from lfs.manage.manufacturers.forms import ManufacturerAddForm, ManufacturerForm
from lfs.manage.forms import seo_form
from lfs.manage.portlets.views import PortletsInlineView
from lfs.catalog.models import Product
from lfs.catalog.settings import VARIANT
from lfs.manage.product_lists import offered_products, picked_products
from lfs.marketing import product_lists
from lfs.manufacturer.models import Manufacturer


class ManageManufacturersView(PermissionRequiredMixin, RedirectView):
    """Dispatches to the first manufacturer or to the add manufacturer form."""

    permission_required = "core.manage_shop"

    def get_redirect_url(self, *args, **kwargs):
        try:
            manufacturer = Manufacturer.objects.all()[0]
            return reverse("lfs_manage_manufacturer", kwargs={"id": manufacturer.id})
        except IndexError:
            return reverse("lfs_manage_no_manufacturers")


class ManufacturerTabMixin:
    """Mixin for tab navigation in Manufacturer views."""

    template_name = "manage/manufacturers/manufacturer.html"
    tab_name: Optional[str] = None

    def get_manufacturer(self) -> Manufacturer:
        """Gets the Manufacturer object."""
        return get_object_or_404(Manufacturer, pk=self.kwargs["id"])

    def get_manufacturers_queryset(self):
        """Returns filtered Manufacturers based on search parameter."""
        queryset = Manufacturer.objects.all().order_by("name")
        search_query = self.request.GET.get("q", "").strip()

        if search_query:
            queryset = queryset.filter(name__icontains=search_query)

        return queryset

    def get_context_data(self, **kwargs) -> Dict[str, Any]:
        """Extends context with tab navigation and Manufacturer."""
        ctx = super().get_context_data(**kwargs)
        manufacturer = getattr(self, "object", None) or self.get_manufacturer()

        ctx.update(
            {
                "manufacturer": manufacturer,
                "active_tab": self.tab_name,
                "tabs": self._get_tabs(manufacturer),
                **self._get_navigation_context(manufacturer),
            }
        )
        return ctx

    def _get_tabs(self, manufacturer: Manufacturer) -> List[Tuple[str, str]]:
        """Creates tab navigation URLs with search parameter."""
        search_query = self.request.GET.get("q", "").strip()

        # Add search parameter if present
        if search_query:
            from urllib.parse import urlencode

            query_params = urlencode({"q": search_query})
        else:
            query_params = ""

        tabs = [
            (
                "data",
                reverse("lfs_manage_manufacturer", args=[manufacturer.pk])
                + (f"?{query_params}" if query_params else ""),
            ),
            (
                "products",
                reverse("lfs_manage_manufacturer_products", args=[manufacturer.pk])
                + (f"?{query_params}" if query_params else ""),
            ),
            (
                "seo",
                reverse("lfs_manage_manufacturer_seo", args=[manufacturer.pk])
                + (f"?{query_params}" if query_params else ""),
            ),
            (
                "portlets",
                reverse("lfs_manage_manufacturer_portlets", args=[manufacturer.pk])
                + (f"?{query_params}" if query_params else ""),
            ),
        ]

        return tabs

    def _get_navigation_context(self, manufacturer: Manufacturer) -> Dict[str, Any]:
        """Returns navigation context data."""
        return {
            "manufacturer": manufacturer,
            "manufacturers": self.get_manufacturers_queryset(),
            "search_query": self.request.GET.get("q", ""),
        }


class ManufacturerDataView(PermissionRequiredMixin, ManufacturerTabMixin, UpdateView):
    """View for data tab of a Manufacturer."""

    model = Manufacturer
    form_class = ManufacturerForm
    tab_name = "data"
    help_anchor = "manufacturers-management-data"
    pk_url_kwarg = "id"
    permission_required = "core.manage_shop"

    def get_success_url(self) -> str:
        """Stays on the data tab after successful save."""
        return reverse("lfs_manage_manufacturer", kwargs={"id": self.object.pk})

    def form_valid(self, form):
        """Saves and shows success message."""
        # Handle image deletion if checkbox is checked
        if self.request.POST.get("delete_image"):
            # Delete the stored file and clear it on the form's instance, which the form saves below; clearing it
            # on a fresh copy only would let the form save the old file name back.
            stored = self.get_object().image
            if stored:
                stored.delete(save=False)
            form.instance.image = None

        response = super().form_valid(form)
        messages.success(self.request, pgettext_lazy("manage", "Manufacturer data has been saved."))
        return response


class ManufacturerProductsView(PermissionRequiredMixin, ManufacturerTabMixin, TemplateView):
    """Products tab of a manufacturer: the products offered on the left, each with the manufacturer it has now, the
    products of the manufacturer on the right, moved by drag and drop (product-lists.js) and saved at once with the
    save pill.

    Both lists load page by page, so the save pill's form sends only the changes: the ids of the products added as
    "add" (moved here from the manufacturer they had) and of those removed as "remove" (left without manufacturer);
    the other products stay. Moving products from another manufacturer needs "confirmed", which the save pill sends
    after asking in a modal (ManufacturerProductsMoveConfirmView). Unknown or repeated products, variants to add,
    products to remove that are not the manufacturer's, unconfirmed moves and invalid values are refused with 400 and
    nothing is stored. Saving saves each changed product, which clears the shop's caches."""

    tab_name = "products"
    help_anchor = "manufacturers-management-products"
    permission_required = "core.manage_shop"

    def post(self, request: HttpRequest, *args: object, **kwargs: object) -> HttpResponse:
        """Add and remove the products sent, then redirect to the tab with its products filter."""
        manufacturer = self.get_manufacturer()
        try:
            added = product_lists.parse_ids(request.POST.getlist("add"))
            removed = product_lists.parse_ids(request.POST.getlist("remove"))
            product_lists.change_manufacturer(manufacturer, added, removed, bool(request.POST.get("confirmed")))
        except product_lists.InvalidIds as error:
            return HttpResponseBadRequest(str(error))
        messages.success(request, pgettext_lazy("manage", "The products of the manufacturer have been saved."))
        query = {"keep-filters": "1"}
        if request.GET.get("q"):
            query["q"] = request.GET["q"]
        url = reverse("lfs_manage_manufacturer_products", kwargs={"id": manufacturer.pk})
        return HttpResponseRedirect(f"{url}?{urlencode(query)}")

    def get_context_data(self, **kwargs: Any) -> Dict[str, Any]:
        """A page of the manufacturer's products, the products offered with the filters of the request, and what the
        picked list shows."""
        ctx = super().get_context_data(**kwargs)
        manufacturer = ctx["manufacturer"]
        listed = Product.objects.filter(manufacturer=manufacturer)
        picked = picked_products(self.request, listed)
        offered = offered_products(
            self.request,
            "manufacturer_products",
            listed.values_list("pk", flat=True),
            Product.objects.exclude(sub_type=VARIANT).select_related("manufacturer"),
        )
        product_lists.add_variant_options(picked["listed"] + list(offered["page"] or []))
        ctx.update(offered)
        ctx.update(picked)
        ctx.update(
            {
                "title": pgettext_lazy("manage", "Products of this manufacturer"),
                "icon": "bi-check-circle",
                "unordered": True,
                "changes": True,
                "show_manufacturer": True,
            }
        )
        return ctx


class ManufacturerProductsMoveConfirmView(PermissionRequiredMixin, TemplateView):
    """Asks in the large modal to confirm saving the Products tab of a manufacturer while it moves products here from
    other manufacturers: of the products added (``product``), those that have another manufacturer, each with it. The
    confirming button submits the tab's form with ``confirmed``."""

    template_name = "manage/manufacturers/move_products.html"
    permission_required = "core.manage_shop"

    def get_context_data(self, **kwargs: Any) -> Dict[str, Any]:
        """The manufacturer and the products added that move here from another manufacturer, by name."""
        ctx = super().get_context_data(**kwargs)
        manufacturer = get_object_or_404(Manufacturer, pk=self.kwargs["id"])
        ids = [i for i in self.request.GET.getlist("product") if i.isdigit()]
        products = (
            Product.objects.filter(pk__in=ids, manufacturer__isnull=False)
            .exclude(manufacturer=manufacturer)
            .select_related("manufacturer")
            .order_by("name")
        )
        ctx.update({"manufacturer": manufacturer, "products": products})
        return ctx


class ManufacturerSEOView(PermissionRequiredMixin, ManufacturerTabMixin, UpdateView):
    """View for SEO tab of a Manufacturer."""

    model = Manufacturer
    form_class = seo_form(Manufacturer)
    tab_name = "seo"
    help_anchor = "manufacturers-management-seo"
    pk_url_kwarg = "id"
    permission_required = "core.manage_shop"

    def get_success_url(self) -> str:
        """Stays on the SEO tab after successful save."""
        return reverse("lfs_manage_manufacturer_seo", kwargs={"id": self.object.pk})

    def form_valid(self, form):
        """Saves and shows success message."""
        response = super().form_valid(form)
        messages.success(self.request, pgettext_lazy("manage", "SEO data has been saved."))
        return response


class ManufacturerPortletsView(PermissionRequiredMixin, ManufacturerTabMixin, TemplateView):
    """View for portlets tab of a Manufacturer."""

    tab_name = "portlets"
    help_anchor = "manufacturers-management-portlets"
    permission_required = "core.manage_shop"

    def get_context_data(self, **kwargs) -> Dict[str, Any]:
        """Extends context with portlets."""
        ctx = super().get_context_data(**kwargs)
        manufacturer = self.get_manufacturer()
        ctx["portlets"] = PortletsInlineView().get(self.request, manufacturer)
        return ctx


class ManufacturerCreateView(HtmxRedirectMixin, SuccessMessageMixin, PermissionRequiredMixin, CreateView):
    """Provides a form to add a new manufacturer."""

    model = Manufacturer
    form_class = ManufacturerAddForm
    template_name = "manage/manufacturers/add_manufacturer.html"
    permission_required = "core.manage_shop"
    success_message = pgettext_lazy("manage", "Manufacturer has been added.")

    def get_success_url(self):
        return reverse("lfs_manage_manufacturer", kwargs={"id": self.object.id})


class ManufacturerDeleteConfirmView(PermissionRequiredMixin, TemplateView):
    """Provides a modal form to confirm deletion of a manufacturer."""

    template_name = "manage/manufacturers/delete_manufacturer.html"
    permission_required = "core.manage_shop"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["manufacturer"] = get_object_or_404(Manufacturer, pk=self.kwargs["id"])
        return context


class ManufacturerDeleteView(DirectDeleteMixin, SuccessMessageMixin, PermissionRequiredMixin, DeleteView):
    """Deletes manufacturer with passed id."""

    model = Manufacturer
    pk_url_kwarg = "id"
    permission_required = "core.manage_shop"
    success_message = pgettext_lazy("manage", "Manufacturer has been deleted.")

    def get_success_url(self):
        return reverse("lfs_manage_manufacturers")


class ManufacturerViewByIDView(PermissionRequiredMixin, RedirectView):
    """Displays manufacturer with passed id."""

    permission_required = "core.manage_shop"

    def get_redirect_url(self, *args, **kwargs):
        manufacturer_id = self.kwargs["id"]
        manufacturer = lfs_get_object_or_404(Manufacturer, pk=manufacturer_id)
        return reverse("lfs_manufacturer", kwargs={"slug": manufacturer.slug})


class NoManufacturersView(PermissionRequiredMixin, TemplateView):
    """Displays that there are no manufacturers."""

    template_name = "manage/manufacturers/no_manufacturers.html"
    permission_required = "core.manage_shop"


class ManufacturersAjaxView(PermissionRequiredMixin, View):
    """Returns list of manufacturers for autocomplete"""

    permission_required = "core.manage_shop"

    def get(self, request, *args, **kwargs):
        term = request.GET.get("term", "")
        manufacturers = Manufacturer.objects.filter(name__istartswith=term)[:10]

        out = []
        for man in manufacturers:
            out.append({"label": man.name, "value": man.pk})

        return JsonResponse(out, safe=False)
